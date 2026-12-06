import uuid
from typing import Callable
from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse
from backend.app.core.config import settings
from backend.app.core.logging import request_id_ctx
from backend.app.core.rate_limit import get_rate_limiter


class SecurityAndCorrelationMiddleware(BaseHTTPMiddleware):
    """
    Application-wide gateway middleware responsible for:
    1. Cryptographic/Deterministic request correlation IDs (x-request-id)
    2. Global request size limit enforcement (HTTP 413 Payload Too Large)
    3. Global per-IP rate limiting defense with Retry-After (HTTP 429)
    4. Strict HTTP security headers on all responses (HSTS, CSP, X-Frame-Options, etc.)
    """

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        # 1. Correlation Request ID
        req_id = request.headers.get("x-request-id")
        if not req_id or len(req_id) > 64:
            req_id = f"req_{uuid.uuid4().hex[:12]}"
        request.state.request_id = req_id

        # Bind request correlation ID to contextual structured logger
        ctx_token = request_id_ctx.set(req_id)

        try:
            # 2. Request Payload Size Check (guard against memory exhaustion / DoS)
            content_length = request.headers.get("content-length")
            if content_length:
                try:
                    size_bytes = int(content_length)
                    if size_bytes > settings.MAX_REQUEST_SIZE_BYTES:
                        return JSONResponse(
                            status_code=413,
                            content={
                                "message": (
                                    f"Request payload exceeds maximum allowed size of "
                                    f"{settings.MAX_REQUEST_SIZE_BYTES} bytes."
                                ),
                                "code": "PAYLOAD_TOO_LARGE",
                                "statusCode": 413,
                                "requestId": req_id,
                            },
                            headers={"x-request-id": req_id},
                        )
                except ValueError:
                    pass

            # 3. Global Rate Limiting Defense (excludes diagnostic/health check endpoints)
            exempt_paths = {
                "/health",
                "/api/health",
                "/api/health/database",
                f"{settings.API_V1_PREFIX}/health",
                f"{settings.API_V1_PREFIX}/health/database",
            }

            if request.url.path not in exempt_paths:
                forwarded = request.headers.get("x-forwarded-for")
                if forwarded:
                    client_ip = forwarded.split(",")[0].strip()
                else:
                    client_ip = request.client.host if request.client else "127.0.0.1"

                limiter = get_rate_limiter()
                is_limited, remaining, retry_after = await limiter.is_rate_limited(
                    key=f"global:ip:{client_ip}",
                    limit=settings.RATE_LIMIT_PER_MINUTE,
                    window_seconds=60,
                )

                if is_limited:
                    return JSONResponse(
                        status_code=429,
                        content={
                            "message": "Too many requests. Please slow down and try again later.",
                            "code": "RATE_LIMITED",
                            "statusCode": 429,
                            "requestId": req_id,
                        },
                        headers={
                            "x-request-id": req_id,
                            "Retry-After": str(retry_after),
                            "X-RateLimit-Limit": str(settings.RATE_LIMIT_PER_MINUTE),
                            "X-RateLimit-Remaining": "0",
                        },
                    )

            # 4. Dispatch Request to Downstream Layer
            response: Response = await call_next(request)

            # 5. Attach Comprehensive Security Headers
            response.headers["x-request-id"] = req_id
            response.headers["X-Content-Type-Options"] = "nosniff"
            response.headers["X-Frame-Options"] = "DENY"
            response.headers["X-XSS-Protection"] = "1; mode=block"
            response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
            response.headers["Permissions-Policy"] = "geolocation=(), camera=(), microphone=(), payment=(), usb=()"
            response.headers["Content-Security-Policy"] = (
                "default-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"
            )

            is_dev = settings.APP_ENV.lower() in ("development", "dev")
            if not is_dev or request.url.scheme == "https":
                response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"

            return response
        finally:
            request_id_ctx.reset(ctx_token)
