import uuid
from datetime import timedelta
import pytest
from httpx import AsyncClient
from backend.app.core.config import settings
from backend.app.core.security import create_access_token
from backend.app.models.user import User
from backend.tests.conftest import TestSessionLocal


# ------------------------------------------------------------------------------
# 1. SQL Injection Strings in Every Search and Filter Parameter
# ------------------------------------------------------------------------------

SQLI_PAYLOADS = [
    "' OR '1'='1",
    "' OR 1=1 --",
    "'; DROP TABLE users; --",
    "admin'--",
    '" OR ""="',
    "' UNION SELECT null, null, null--",
    "1' AND (SELECT 1 FROM (SELECT COUNT(*), CONCAT((SELECT 'PWND'), FLOOR(RAND(0)*2)) x FROM information_schema.tables GROUP BY x) a)--",
    "SLEEP(5)",
    "1' OR '1'='1' /*",
    "' OR ''='",
]


@pytest.mark.asyncio
@pytest.mark.parametrize("payload", SQLI_PAYLOADS)
async def test_sqli_in_assessment_search_and_filters(client: AsyncClient, assessor_headers: dict, payload: str):
    # Parameterized query check: Search and status filter
    res = await client.get(
        f"/assessments?search={payload}&status={payload}",
        headers=assessor_headers,
    )
    # The API should gracefully handle the search (200 with 0 matches or 422 if strict enum on status), never 500!
    assert res.status_code in (200, 422)
    assert "error" not in res.text.lower() or res.status_code == 422

    # Verify users table was NOT dropped
    async with TestSessionLocal() as session:
        user = await session.get(User, "u-001")
        assert user is not None


@pytest.mark.asyncio
@pytest.mark.parametrize("payload", SQLI_PAYLOADS)
async def test_sqli_in_assets_search_and_filters(client: AsyncClient, assessor_headers: dict, payload: str):
    res = await client.get(
        f"/assets?search={payload}&type={payload}&severity={payload}",
        headers=assessor_headers,
    )
    assert res.status_code in (200, 422)


@pytest.mark.asyncio
@pytest.mark.parametrize("payload", SQLI_PAYLOADS)
async def test_sqli_in_findings_search_and_filters(client: AsyncClient, assessor_headers: dict, payload: str):
    res = await client.get(
        f"/findings?search={payload}&severity={payload}&status={payload}&asset_id={payload}&assessment_id={payload}",
        headers=assessor_headers,
    )
    assert res.status_code in (200, 422)


@pytest.mark.asyncio
@pytest.mark.parametrize("payload", SQLI_PAYLOADS)
async def test_sqli_in_audit_logs_search_and_filters(client: AsyncClient, admin_headers: dict, payload: str):
    res = await client.get(
        f"/audit-logs?search={payload}&action={payload}&user_id={payload}",
        headers=admin_headers,
    )
    assert res.status_code in (200, 422)


@pytest.mark.asyncio
@pytest.mark.parametrize("payload", SQLI_PAYLOADS)
async def test_sqli_in_notifications_and_reports(client: AsyncClient, assessor_headers: dict, payload: str):
    # Notifications filter
    res_notif = await client.get(
        f"/notifications?search={payload}",
        headers=assessor_headers,
    )
    assert res_notif.status_code in (200, 422)

    # Reports filter
    res_rpt = await client.get(
        f"/reports?search={payload}&type={payload}",
        headers=assessor_headers,
    )
    assert res_rpt.status_code in (200, 422)


# ------------------------------------------------------------------------------
# 2. XSS Payloads Stored and Returned as Inert Data
# ------------------------------------------------------------------------------

XSS_PAYLOADS = [
    "<script>alert('XSS')</script>",
    "<img src=x onerror=alert(1)>",
    "<svg/onload=alert('XSS')>",
    "javascript:alert(document.cookie)",
    "\"><script>alert(1)</script>",
    "';alert(String.fromCharCode(88,83,83))//",
]


@pytest.mark.asyncio
@pytest.mark.parametrize("xss", XSS_PAYLOADS)
async def test_xss_stored_and_returned_as_inert_data_in_findings(
    client: AsyncClient,
    admin_headers: dict,
    assessor_headers: dict,
    xss: str,
):
    # 1. Update finding title/description with XSS payload
    res_list = await client.get("/findings", headers=assessor_headers)
    assert res_list.status_code == 200
    findings = res_list.json()["data"]
    assert len(findings) > 0
    target_finding_id = findings[0]["id"]

    # 2. Update status with notes containing XSS
    patch_res = await client.patch(
        f"/findings/{target_finding_id}",
        headers=assessor_headers,
        json={"status": "in_review", "notes": xss},
    )
    assert patch_res.status_code == 200
    assert patch_res.headers.get("content-type").startswith("application/json")
    assert patch_res.headers.get("x-content-type-options") == "nosniff"

    # 3. Retrieve finding and assert the payload is returned as pure inert string in JSON
    get_res = await client.get(f"/findings/{target_finding_id}", headers=assessor_headers)
    assert get_res.status_code == 200
    assert get_res.headers.get("content-type").startswith("application/json")
    assert get_res.headers.get("x-content-type-options") == "nosniff"
    # Content is safely enclosed in JSON without executing
    body = get_res.json()
    assert body["data"]["id"] == target_finding_id
    assert body["data"]["notes"] == xss


@pytest.mark.asyncio
@pytest.mark.parametrize("xss", XSS_PAYLOADS[:3])
async def test_xss_stored_and_returned_inertly_in_user_profile(
    client: AsyncClient,
    xss: str,
):
    # Register user with XSS payload in name
    email = f"xss_{uuid.uuid4().hex[:8]}@example.com"
    reg_res = await client.post(
        "/auth/register",
        json={
            "name": xss,
            "email": email,
            "password": "SecurePassword123!",
            "organizationName": f"Org {xss}",
        },
    )
    assert reg_res.status_code == 201
    assert reg_res.headers.get("content-type").startswith("application/json")
    assert reg_res.headers.get("x-content-type-options") == "nosniff"
    body = reg_res.json()
    assert body["data"]["name"] == xss  # Faithfully preserved as inert string


# ------------------------------------------------------------------------------
# 3. Authentication & Token Verification (Missing, Invalid, Expired, Revoked)
# ------------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_protected_endpoints_reject_missing_token(client: AsyncClient):
    protected_urls = [
        "/auth/me",
        "/assessments",
        "/findings",
        "/assets",
        "/notifications",
        "/reports",
        "/dashboard/summary",
        "/dashboard/severity-distribution",
        "/dashboard/recent-assessments",
        "/dashboard/remediation-progress",
        "/dashboard/stats",
        "/users",
        "/audit-logs",
        "/settings",
    ]
    for url in protected_urls:
        res = await client.get(url)
        assert res.status_code == 401, f"URL {url} failed to reject missing token"
        assert res.json()["code"] == "UNAUTHORIZED"


@pytest.mark.asyncio
async def test_protected_endpoints_reject_invalid_and_tampered_token(client: AsyncClient):
    bad_tokens = [
        "not-a-token-at-all",
        "Bearer",
        "Bearer abc.def.ghi",
        "Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.invalidpayload.invalidsig",
    ]
    for tok in bad_tokens:
        res = await client.get("/auth/me", headers={"Authorization": tok})
        assert res.status_code == 401
        assert res.json()["code"] == "UNAUTHORIZED"


@pytest.mark.asyncio
async def test_protected_endpoints_reject_expired_token(client: AsyncClient):
    expired = create_access_token(
        subject="u-001",
        role="security_assessor",
        email="jason.rivera@acmesecurity.io",
        name="Jason Rivera",
        expires_delta=timedelta(minutes=-30),
    )
    res = await client.get("/auth/me", headers={"Authorization": f"Bearer {expired}"})
    assert res.status_code == 401
    assert "expired" in res.json()["message"].lower()


@pytest.mark.asyncio
async def test_protected_endpoints_reject_revoked_token(client: AsyncClient):
    # 1. Login to get live token with jti
    login_res = await client.post(
        "/auth/login",
        json={"email": "jason.rivera@acmesecurity.io", "password": "SecretPassword123!"},
    )
    assert login_res.status_code == 200
    token = login_res.json()["data"]["token"]
    headers = {"Authorization": f"Bearer {token}"}

    # 2. Token works
    res1 = await client.get("/auth/me", headers=headers)
    assert res1.status_code == 200

    # 3. Logout
    logout_res = await client.post("/auth/logout", headers=headers)
    assert logout_res.status_code == 200

    # 4. Token is now revoked
    res2 = await client.get("/auth/me", headers=headers)
    assert res2.status_code == 401
    assert "revoked" in res2.json()["message"].lower()


# ------------------------------------------------------------------------------
# 4. Role Authorization (Viewer vs Assessor vs Admin)
# ------------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_viewer_cannot_mutate_resources(client: AsyncClient, viewer_headers: dict, assessor_headers: dict):
    # Viewer cannot create assessment
    res_asm = await client.post(
        "/assessments",
        headers=viewer_headers,
        json={"targetUrl": "https://demo.example.com", "profile": "standard", "authorized": True},
    )
    assert res_asm.status_code == 403
    assert res_asm.json()["code"] == "FORBIDDEN"

    # Viewer cannot patch finding
    res_list = await client.get("/findings", headers=assessor_headers)
    assert res_list.status_code == 200
    target_finding_id = res_list.json()["data"][0]["id"]

    res_fnd = await client.patch(
        f"/findings/{target_finding_id}",
        headers=viewer_headers,
        json={"status": "false_positive", "notes": "Testing"},
    )
    assert res_fnd.status_code == 403

    # Viewer cannot generate report
    res_rpt = await client.post(
        "/reports",
        headers=viewer_headers,
        json={"assessmentId": "asm-001", "format": "pdf"},
    )
    assert res_rpt.status_code == 403

    # Viewer cannot manage users
    res_usr = await client.get("/users", headers=viewer_headers)
    assert res_usr.status_code == 403

    # Viewer cannot access audit logs
    res_aud = await client.get("/audit-logs", headers=viewer_headers)
    assert res_aud.status_code == 403


@pytest.mark.asyncio
async def test_assessor_cannot_manage_users_or_audit_logs(client: AsyncClient, assessor_headers: dict):
    # Assessor cannot list users
    res_users = await client.get("/users", headers=assessor_headers)
    assert res_users.status_code == 403

    # Assessor cannot view audit logs
    res_audit = await client.get("/audit-logs", headers=assessor_headers)
    assert res_audit.status_code == 403


# ------------------------------------------------------------------------------
# 5. CSRF Header Missing on State-Changing Requests
# ------------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_csrf_protection_on_mutating_requests(client: AsyncClient):
    # 1. Login to obtain access_token and csrf_token cookies
    login_res = await client.post(
        "/auth/login",
        json={"email": "jason.rivera@acmesecurity.io", "password": "SecretPassword123!"},
    )
    assert login_res.status_code == 200
    access_token_cookie = login_res.cookies.get("access_token")
    csrf_cookie = login_res.cookies.get("csrf_token")
    assert access_token_cookie is not None
    assert csrf_cookie is not None

    cookie_jar = {"access_token": access_token_cookie, "csrf_token": csrf_cookie}

    # 2. Mutating request (POST /auth/change-password) with cookies but NO X-CSRF-Token header -> 403
    no_csrf_res = await client.post(
        "/auth/change-password",
        cookies=cookie_jar,
        json={"currentPassword": "SecretPassword123!", "newPassword": "NewPassword123!"},
    )
    assert no_csrf_res.status_code == 403
    assert "csrf" in no_csrf_res.json()["message"].lower()

    # 3. Mutating request with incorrect X-CSRF-Token header -> 403
    bad_csrf_res = await client.post(
        "/auth/change-password",
        cookies=cookie_jar,
        headers={"X-CSRF-Token": "completely_wrong_csrf_token_value_here"},
        json={"currentPassword": "SecretPassword123!", "newPassword": "NewPassword123!"},
    )
    assert bad_csrf_res.status_code == 403
    assert "csrf" in bad_csrf_res.json()["message"].lower()


# ------------------------------------------------------------------------------
# 6. Malformed Requests & Oversized Payloads
# ------------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_malformed_json_requests(client: AsyncClient, assessor_headers: dict):
    # Broken JSON syntax
    headers = dict(assessor_headers)
    headers["Content-Type"] = "application/json"
    res = await client.post(
        "/assessments",
        headers=headers,
        content=b"{invalid_json: 123",
    )
    assert res.status_code == 422
    assert res.json()["code"] == "VALIDATION_ERROR"


@pytest.mark.asyncio
async def test_malformed_field_types(client: AsyncClient, assessor_headers: dict):
    # Passing int where string expected
    res = await client.post(
        "/assessments",
        headers=assessor_headers,
        json={"targetUrl": 12345, "profile": "standard", "authorized": True},
    )
    assert res.status_code == 422

    # Negative pagination parameters
    res_page = await client.get(
        "/assessments?page=-5&pageSize=-10",
        headers=assessor_headers,
    )
    assert res_page.status_code == 422


@pytest.mark.asyncio
async def test_oversized_payload_rejected(client: AsyncClient):
    # Advertise oversized Content-Length exceeding 2MB limit
    oversized_len = settings.MAX_REQUEST_SIZE_BYTES + 4096
    res = await client.post(
        "/auth/login",
        headers={"Content-Length": str(oversized_len)},
        content=b"A" * 50,
    )
    assert res.status_code == 413
    assert res.json()["code"] == "PAYLOAD_TOO_LARGE"
