import secrets
import uuid
from httpx import AsyncClient
import pytest
from pydantic_core import ValidationError
from sqlalchemy import select

from backend.app.core.config import Settings, settings
from backend.app.core.rate_limit import reset_rate_limits
from backend.app.models.audit_log import AuditLog
from backend.app.models.user import User
from backend.app.services.audit_service import AuditService
from backend.app.services.scope_service import ScopeService
from backend.app.services.user_service import UserService
from backend.tests.conftest import TestSessionLocal


# ------------------------------------------------------------------------------
# 1. Rate Limiting Tests (429 with Retry-After)
# ------------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_rate_limiting_429_on_login(client: AsyncClient):
    await reset_rate_limits()

    limit = settings.RATE_LIMIT_LOGIN_PER_MINUTE
    # Exhaust rate limit quota
    for i in range(limit):
        res = await client.post(
            "/auth/login",
            json={"email": "wrong@example.com", "password": "WrongPassword123!"},
        )
        assert res.status_code in (401, 404, 422)

    # Exceeded attempt must yield 429 with Retry-After header
    limited_res = await client.post(
        "/auth/login",
        json={"email": "wrong@example.com", "password": "WrongPassword123!"},
    )
    assert limited_res.status_code == 429
    assert limited_res.json()["code"] == "RATE_LIMITED"
    assert "Retry-After" in limited_res.headers
    retry_after = int(limited_res.headers["Retry-After"])
    assert retry_after > 0


@pytest.mark.asyncio
async def test_rate_limiting_429_on_registration(client: AsyncClient):
    await reset_rate_limits()

    limit = settings.RATE_LIMIT_REGISTER_PER_MINUTE
    for i in range(limit):
        res = await client.post(
            "/auth/register",
            json={
                "name": f"User {i}",
                "email": f"newuser_{i}_{uuid.uuid4().hex[:6]}@example.com",
                "password": "StrongPassword123!",
            },
        )
        assert res.status_code in (201, 409)

    # Exceeded registration
    limited_res = await client.post(
        "/auth/register",
        json={
            "name": "Excess User",
            "email": "excess@example.com",
            "password": "StrongPassword123!",
        },
    )
    assert limited_res.status_code == 429
    assert limited_res.json()["code"] == "RATE_LIMITED"
    assert "Retry-After" in limited_res.headers


@pytest.mark.asyncio
async def test_rate_limiting_429_on_assessment_creation(client: AsyncClient, assessor_headers: dict):
    await reset_rate_limits()

    limit = settings.RATE_LIMIT_ASSESSMENT_CREATE_PER_MINUTE
    for i in range(limit):
        res = await client.post(
            "/assessments",
            headers=assessor_headers,
            json={
                "targetUrl": "https://api.example.com",
                "profile": "standard",
                "authorized": True,
            },
        )
        # First one might succeed or conflict if running; status should not be 429
        assert res.status_code != 429

    limited_res = await client.post(
        "/assessments",
        headers=assessor_headers,
        json={
            "targetUrl": "https://api.example.com",
            "profile": "standard",
            "authorized": True,
        },
    )
    assert limited_res.status_code == 429
    assert limited_res.json()["code"] == "RATE_LIMITED"
    assert "Retry-After" in limited_res.headers


# ------------------------------------------------------------------------------
# 2. CORS Tests (Allow/Deny and Production Wildcard Prohibition)
# ------------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_cors_allowed_origin(client: AsyncClient):
    allowed_origin = "http://localhost:5173"
    response = await client.get(
        "/health",
        headers={"Origin": allowed_origin},
    )
    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") == allowed_origin
    assert response.headers.get("access-control-allow-credentials") == "true"


@pytest.mark.asyncio
async def test_cors_denied_origin(client: AsyncClient):
    unauthorized_origin = "https://unauthorized-malicious-site.evil"
    response = await client.get(
        "/health",
        headers={"Origin": unauthorized_origin},
    )
    assert response.status_code == 200
    # Starlette CORSMiddleware does NOT set access-control-allow-origin for unauthorized origins
    assert response.headers.get("access-control-allow-origin") != unauthorized_origin


def test_cors_wildcard_prohibited_in_production():
    with pytest.raises(ValidationError) as exc:
        Settings(
            APP_ENV="production",
            JWT_SECRET_KEY=secrets.token_hex(32),
            CORS_ORIGINS=["*"],
        )
    assert "Wildcard '*' in CORS_ORIGINS is strictly prohibited in production" in str(exc.value)


# ------------------------------------------------------------------------------
# 3. Security Headers Tests
# ------------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_comprehensive_security_headers_present(client: AsyncClient):
    response = await client.get("/health")
    assert response.status_code == 200

    headers = response.headers
    assert headers.get("X-Content-Type-Options") == "nosniff"
    assert headers.get("X-Frame-Options") == "DENY"
    assert headers.get("Referrer-Policy") == "strict-origin-when-cross-origin"
    assert "geolocation=()" in headers.get("Permissions-Policy", "")
    assert "camera=()" in headers.get("Permissions-Policy", "")
    assert "default-src 'none'" in headers.get("Content-Security-Policy", "")
    assert "frame-ancestors 'none'" in headers.get("Content-Security-Policy", "")
    assert "x-request-id" in headers


# ------------------------------------------------------------------------------
# 4. Request Payload Size Limits & Error Sanitization
# ------------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_request_payload_too_large_413(client: AsyncClient):
    # Simulate a payload that advertises exceeding the 2MB limit
    oversized_bytes = settings.MAX_REQUEST_SIZE_BYTES + 1024
    response = await client.post(
        "/auth/login",
        headers={"Content-Length": str(oversized_bytes)},
        content=b"A" * 100,  # small mock body but oversized content-length header
    )
    assert response.status_code == 413
    assert response.json()["code"] == "PAYLOAD_TOO_LARGE"


# ------------------------------------------------------------------------------
# 5. Audit Logging Service & Action Coverage Tests
# ------------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_audit_log_metadata_never_contains_secrets():
    # Pass various sensitive keys and tokens
    dirty_metadata = {
        "password": "MySuperSecretPassword123!",
        "token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.e30.fake_signature_part_here",
        "nested": {
            "api_key": "sec_live_999999999",
            "csrf_token": "csrf_token_value_abc",
            "normal_field": "safe_value",
        },
        "secret": "top_secret_key",
    }

    sanitized = AuditService.sanitize_metadata(dirty_metadata)

    assert sanitized["password"] == "[REDACTED]"
    assert sanitized["secret"] == "[REDACTED]"
    assert sanitized["token"] == "[REDACTED]"
    assert sanitized["nested"]["api_key"] == "[REDACTED]"
    assert sanitized["nested"]["csrf_token"] == "[REDACTED]"
    assert sanitized["nested"]["normal_field"] == "safe_value"

    # Ensure log_audit stores sanitized metadata in database
    async with TestSessionLocal() as session:
        log = await AuditService.log_audit(
            session=session,
            user_id="u-001",
            action="TEST_SENSITIVE_REDACTION",
            entity_type="SecurityTest",
            entity_id="test-1",
            metadata=dirty_metadata,
            ip_address="192.168.1.100",
        )
        assert log is not None
        assert log.log_metadata["password"] == "[REDACTED]"
        assert log.log_metadata["nested"]["api_key"] == "[REDACTED]"


@pytest.mark.asyncio
async def test_audit_entries_created_for_all_actions(
    client: AsyncClient,
    admin_headers: dict,
    assessor_headers: dict,
):
    await reset_rate_limits()

    # 1. Login success & failure
    await client.post(
        "/auth/login",
        json={"email": "wrong@example.com", "password": "WrongPassword123!"},
    )
    res_login = await client.post(
        "/auth/login",
        json={"email": "jason.rivera@acmesecurity.io", "password": "SecretPassword123!"},
    )
    assert res_login.status_code == 200

    # 2. Registration
    test_email = f"audit_reg_{uuid.uuid4().hex[:6]}@example.com"
    await client.post(
        "/auth/register",
        json={"name": "Audit Reg", "email": test_email, "password": "StrongPassword123!"},
    )

    # 3. Assessment creation
    res_create = await client.post(
        "/assessments",
        headers=assessor_headers,
        json={"targetUrl": "https://api.example.com", "profile": "standard", "authorized": True},
    )
    assessment_id = res_create.json()["data"]["id"]

    # 4. Assessment start
    await client.post(
        f"/assessments/{assessment_id}/start",
        headers=assessor_headers,
    )

    # 5. Assessment cancel
    await client.post(
        f"/assessments/{assessment_id}/cancel",
        headers=assessor_headers,
    )

    # 6. Report generation (CSV & PDF)
    await client.get(
        f"/reports/{assessment_id}/export?format=csv",
        headers=assessor_headers,
    )
    await client.get(
        f"/reports/{assessment_id}/export?format=pdf",
        headers=assessor_headers,
    )

    # 7. Scope change
    async with TestSessionLocal() as session:
        admin_user = (await session.execute(select(User).where(User.email == "admin@reconshield.io"))).scalar_one()
        await ScopeService.create_scope(
            session=session,
            user=admin_user,
            pattern="*.audit-scope.io",
            owner="Audit Test Org",
        )
        await session.commit()

    # 8. Role change
    async with TestSessionLocal() as session:
        admin_user = (await session.execute(select(User).where(User.email == "admin@reconshield.io"))).scalar_one()
        viewer_user = (await session.execute(select(User).where(User.email == "viewer@acmesecurity.io"))).scalar_one()
        await UserService.update_role(
            session=session,
            admin_user=admin_user,
            user_id=str(viewer_user.id),
            new_role_name="assessor",
        )
        await session.commit()

    # Verify audit entries in database
    async with TestSessionLocal() as session:
        logs_res = await session.execute(select(AuditLog.action))
        recorded_actions = {row[0] for row in logs_res.all()}

    expected_actions = {
        "AUTH_LOGIN_FAILED",
        "AUTH_LOGIN_SUCCESS",
        "AUTH_REGISTER",
        "CREATE_ASSESSMENT",
        "START_ASSESSMENT",
        "CANCEL_ASSESSMENT",
        "GENERATE_REPORT_CSV",
        "GENERATE_REPORT_PDF",
        "SCOPE_CREATED",
        "USER_ROLE_CHANGED",
    }

    for action in expected_actions:
        assert action in recorded_actions, f"Expected audit action '{action}' was not recorded!"


# ------------------------------------------------------------------------------
# 6. Admin GET /api/audit-logs Endpoint Tests (RBAC, Pagination, Filters)
# ------------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_admin_get_audit_logs_authorized(client: AsyncClient, admin_headers: dict):
    # Retrieve audit logs as admin
    response = await client.get("/audit-logs?page=1&pageSize=10", headers=admin_headers)
    assert response.status_code == 200

    body = response.json()
    assert "data" in body
    assert "total" in body
    assert "page" in body
    assert body["page"] == 1
    assert isinstance(body["data"], list)
    assert len(body["data"]) > 0

    first_log = body["data"][0]
    assert "id" in first_log
    assert "action" in first_log
    assert "entityType" in first_log


@pytest.mark.asyncio
async def test_admin_get_audit_logs_filtering(client: AsyncClient, admin_headers: dict):
    # Filter by specific action
    response = await client.get(
        "/audit-logs?action=AUTH_LOGIN_SUCCESS&page=1&pageSize=5",
        headers=admin_headers,
    )
    assert response.status_code == 200
    body = response.json()
    for log in body["data"]:
        assert log["action"] == "AUTH_LOGIN_SUCCESS"


@pytest.mark.asyncio
async def test_admin_get_audit_logs_viewer_forbidden(client: AsyncClient, viewer_headers: dict):
    response = await client.get("/audit-logs", headers=viewer_headers)
    assert response.status_code == 403


@pytest.mark.asyncio
async def test_admin_get_audit_logs_unauthenticated(client: AsyncClient):
    response = await client.get("/audit-logs")
    assert response.status_code == 401
