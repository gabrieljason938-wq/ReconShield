import asyncio
import logging
import sys
from contextlib import asynccontextmanager

if sys.platform == "win32":
    try:
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    except (AttributeError, RuntimeError):
        pass
from fastapi import FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, RedirectResponse
from sqlalchemy import text
from backend.app.api.v1.router import api_v1_router
from backend.app.core.config import settings
from backend.app.core.exceptions import ReconShieldException
from backend.app.core.logging import setup_logging
from backend.app.core.middleware import SecurityAndCorrelationMiddleware
from backend.app.db.base import Base
from backend.app.db.session import AsyncSessionLocal, async_engine
from backend.app.db.seed import seed_database

# Configure structured JSON logging with redaction filter
setup_logging(level=settings.LOG_LEVEL)
logger = logging.getLogger("reconshield")

TAGS_METADATA = [
    {
        "name": "Authentication",
        "description": "Session authentication, identity exchange, and token revocation endpoints",
    },
    {
        "name": "Users",
        "description": "Assessor and administrator profile retrieval and management",
    },
    {
        "name": "Dashboard",
        "description": "Aggregated security posture metrics, score calculations, and telemetry trends",
    },
    {
        "name": "Assessments",
        "description": "Ethical security scan creation, real-time pipeline monitoring, and cancellation",
    },
    {
        "name": "Targets",
        "description": "Target domain perimeter scope verification and authorization bounds",
    },
    {
        "name": "Assets",
        "description": "Attack surface inventory, discovered hostnames, IPs, and open service ports",
    },
    {
        "name": "Findings",
        "description": "Vulnerability findings, CVE identifiers, severity triage, and remediation statuses",
    },
    {
        "name": "Reports",
        "description": "Cryptographically verified security assessment reports, PDF and CSV safe exports",
    },
    {
        "name": "Notifications",
        "description": "Real-time security alerts and assessment lifecycle notification stream",
    },
    {
        "name": "Health",
        "description": "Service diagnostic health checks and database connectivity monitoring",
    },
]


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: Ensure database schema is initialized and seed initial verified data
    logger.info("Initializing ReconShield Assessment Engine backend...")
    async with async_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    logger.info("Database schema verified.")

    # Seed baseline development accounts and scopes ONLY in development/testing environments
    app_env = settings.APP_ENV.strip().lower()
    if app_env in ("development", "dev", "test", "testing"):
        await seed_database()
        logger.info("Baseline development data verification complete. System ready.")
    else:
        logger.info(
            "Non-development environment (%s): skipping automatic development seeding. "
            "Use 'python -m backend.app.commands.bootstrap_admin' to provision administrators.",
            settings.APP_ENV,
        )
    yield
    # Shutdown
    await async_engine.dispose()
    logger.info("Database connections closed.")


# Only enable interactive API documentation in development environments
is_dev = settings.APP_ENV.lower() in ("development", "dev", "test", "testing") or settings.DEBUG

app = FastAPI(
    title=settings.PROJECT_NAME,
    version="1.0.0",
    description="ReconShield REST API — Ethical Hacking & Attack Surface Telemetry Engine",
    openapi_tags=TAGS_METADATA,
    docs_url="/docs" if is_dev else None,
    redoc_url="/redoc" if is_dev else None,
    openapi_url="/openapi.json" if is_dev else None,
    lifespan=lifespan,
)

# 1. Custom Security & Correlation Middleware
app.add_middleware(SecurityAndCorrelationMiddleware)

# 2. CORS Middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.BACKEND_CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["x-request-id", "content-disposition", "retry-after", "x-ratelimit-limit", "x-ratelimit-remaining"],
)


# ------------------------------------------------------------------------------
# Exception Handlers (Conforming to ReconShield API Contract & Safety Rules)
# ------------------------------------------------------------------------------


@app.exception_handler(ReconShieldException)
async def reconshield_exception_handler(request: Request, exc: ReconShieldException):
    req_id = getattr(request.state, "request_id", None)
    headers = {"x-request-id": req_id} if req_id else {}
    if hasattr(exc, "headers") and exc.headers:
        headers.update(exc.headers)
    if hasattr(exc, "retry_after") and exc.retry_after:
        headers["Retry-After"] = str(exc.retry_after)

    return JSONResponse(
        status_code=exc.status_code,
        content={
            "message": exc.message,
            "code": exc.code,
            "statusCode": exc.status_code,
            "fieldErrors": exc.field_errors,
            "requestId": req_id,
        },
        headers=headers,
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    req_id = getattr(request.state, "request_id", None)
    field_errors = []
    for err in exc.errors():
        loc = err.get("loc", [])
        field_name = str(loc[-1]) if loc else "body"
        msg = err.get("msg", "Invalid value")
        field_errors.append({"field": field_name, "message": msg})

    return JSONResponse(
        status_code=422,
        content={
            "message": "Validation failed for one or more fields",
            "code": "VALIDATION_ERROR",
            "statusCode": 422,
            "fieldErrors": field_errors,
            "requestId": req_id,
        },
        headers={"x-request-id": req_id} if req_id else {},
    )


@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    req_id = getattr(request.state, "request_id", None)
    status_code_map = {
        401: "UNAUTHORIZED",
        403: "FORBIDDEN",
        404: "NOT_FOUND",
        409: "CONFLICT",
        422: "VALIDATION_ERROR",
        429: "RATE_LIMITED",
    }
    code = status_code_map.get(exc.status_code, "HTTP_ERROR")

    return JSONResponse(
        status_code=exc.status_code,
        content={
            "message": str(exc.detail),
            "code": code,
            "statusCode": exc.status_code,
            "requestId": req_id,
        },
        headers={"x-request-id": req_id} if req_id else {},
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    req_id = getattr(request.state, "request_id", None)
    # Log securely server-side with correlation ID — never leak stack trace to client
    logger.error(
        f"Unhandled exception [req_id={req_id}]: {exc}",
        exc_info=True,
    )
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "message": "An internal server error occurred",
            "code": "INTERNAL_SERVER_ERROR",
            "statusCode": 500,
            "requestId": req_id,
        },
        headers={"x-request-id": req_id} if req_id else {},
    )


# ------------------------------------------------------------------------------
# Health Checks & Documentation Compatibility Routes
# ------------------------------------------------------------------------------


@app.get("/api/health", tags=["Health"])
@app.get("/health", tags=["Health"])
@app.get(f"{settings.API_V1_PREFIX}/health", tags=["Health"])
async def health_check():
    """Liveness health check endpoint."""
    return {
        "status": "healthy",
        "service": settings.PROJECT_NAME,
        "environment": settings.APP_ENV,
        "version": "1.0.0",
    }


@app.get("/api/health/database", tags=["Health"])
async def database_health_check():
    """Diagnostic health check validating database connectivity."""
    try:
        async with AsyncSessionLocal() as session:
            await session.execute(text("SELECT 1"))
        return {
            "status": "healthy",
            "database": "connected",
            "dialect": async_engine.dialect.name,
        }
    except Exception as exc:
        logger.error(f"Database health check failed: {exc}", exc_info=True)
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={
                "status": "degraded",
                "database": "unreachable",
                "message": "Database connection check failed or timed out.",
            },
        )


if is_dev:
    @app.get("/api/docs", include_in_schema=False)
    async def api_docs_redirect():
        return RedirectResponse(url="/docs")

    @app.get("/api/redoc", include_in_schema=False)
    async def api_redoc_redirect():
        return RedirectResponse(url="/redoc")


# Mount API Router under both configured prefix (/api/v1) and /api for direct endpoint compatibility
app.include_router(api_v1_router, prefix=settings.API_V1_PREFIX)
if settings.API_V1_PREFIX != "/api":
    app.include_router(api_v1_router, prefix="/api")

