import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_login_success(client: AsyncClient):
    response = await client.post(
        "/auth/login",
        json={"email": "jason.rivera@acmesecurity.io", "password": "SecretPassword123!"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["isMock"] is False
    assert "token" in body["data"]
    assert body["data"]["user"]["email"] == "jason.rivera@acmesecurity.io"
    assert body["data"]["user"]["role"] == "security_assessor"
    assert body["data"]["user"]["name"] == "Jason Rivera"
    assert "x-request-id" in response.headers

    # Verify cookies
    assert "access_token" in response.cookies
    assert "csrf_token" in response.cookies


@pytest.mark.asyncio
async def test_login_identical_error_for_invalid_password_and_nonexistent_user(client: AsyncClient):
    # 1. Invalid password for existing user
    res_wrong_pw = await client.post(
        "/auth/login",
        json={"email": "jason.rivera@acmesecurity.io", "password": "WrongPassword123!"},
    )
    assert res_wrong_pw.status_code == 401
    body_wrong_pw = res_wrong_pw.json()
    assert body_wrong_pw["code"] == "UNAUTHORIZED"

    # 2. Non-existent user
    res_no_user = await client.post(
        "/auth/login",
        json={"email": "ghost.user@nowhere.com", "password": "SecretPassword123!"},
    )
    assert res_no_user.status_code == 401
    body_no_user = res_no_user.json()
    assert body_no_user["code"] == "UNAUTHORIZED"

    # Verify error message is identical (prevents user enumeration)
    assert body_wrong_pw["message"] == body_no_user["message"]
    assert "Invalid email or password" in body_wrong_pw["message"]


@pytest.mark.asyncio
async def test_get_me_authenticated(client: AsyncClient, assessor_headers: dict):
    response = await client.get("/auth/me", headers=assessor_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["data"]["id"] == "u-001"
    assert body["data"]["email"] == "jason.rivera@acmesecurity.io"
    assert body["data"]["role"] == "security_assessor"


@pytest.mark.asyncio
async def test_get_me_unauthorized(client: AsyncClient):
    response = await client.get("/auth/me")
    assert response.status_code == 401
    body = response.json()
    assert body["code"] == "UNAUTHORIZED"


@pytest.mark.asyncio
async def test_register_creates_viewer_by_default(client: AsyncClient):
    response = await client.post(
        "/auth/register",
        json={
            "name": "Sarah Connor",
            "email": "sarah.connor@skydefense.net",
            "password": "SecurePassword123!",
            "organizationName": "Cyberdyne Security",
        },
    )
    assert response.status_code == 201
    body = response.json()
    assert body["data"]["email"] == "sarah.connor@skydefense.net"
    assert body["data"]["name"] == "Sarah Connor"
    # Registration strictly assigns VIEWER role
    assert body["data"]["role"] == "viewer"

    # Login with newly registered credentials
    login_res = await client.post(
        "/auth/login",
        json={"email": "sarah.connor@skydefense.net", "password": "SecurePassword123!"},
    )
    assert login_res.status_code == 200
    assert login_res.json()["data"]["user"]["role"] == "viewer"


@pytest.mark.asyncio
async def test_register_duplicate_email_rejected(client: AsyncClient):
    # Try to register already seeded assessor email
    response = await client.post(
        "/auth/register",
        json={
            "name": "Duplicate Jason",
            "email": "jason.rivera@acmesecurity.io",
            "password": "SecurePassword123!",
        },
    )
    assert response.status_code == 409
    body = response.json()
    assert body["code"] == "CONFLICT"


@pytest.mark.asyncio
async def test_register_weak_password_rejected(client: AsyncClient):
    # Too short
    res_short = await client.post(
        "/auth/register",
        json={"name": "Weak User", "email": "weak1@test.io", "password": "abc"},
    )
    assert res_short.status_code == 422

    # No numbers/symbols
    res_no_num = await client.post(
        "/auth/register",
        json={"name": "Weak User", "email": "weak2@test.io", "password": "PasswordOnly"},
    )
    assert res_no_num.status_code == 422


@pytest.mark.asyncio
async def test_logout_revokes_jwt_token(client: AsyncClient):
    # 1. Login to obtain a live token with jti
    login_res = await client.post(
        "/auth/login",
        json={"email": "jason.rivera@acmesecurity.io", "password": "SecretPassword123!"},
    )
    assert login_res.status_code == 200
    token = login_res.json()["data"]["token"]
    headers = {"Authorization": f"Bearer {token}"}

    # 2. Token works for /auth/me
    me_res1 = await client.get("/auth/me", headers=headers)
    assert me_res1.status_code == 200

    # 3. Call logout with this token
    logout_res = await client.post("/auth/logout", headers=headers)
    assert logout_res.status_code == 200
    assert logout_res.json()["data"]["success"] is True

    # 4. Subsequent request with the same revoked token is refused with 401
    me_res2 = await client.get("/auth/me", headers=headers)
    assert me_res2.status_code == 401
    assert "revoked" in me_res2.json()["message"].lower()


@pytest.mark.asyncio
async def test_change_password_flow(client: AsyncClient):
    # 1. Register a test user
    reg = await client.post(
        "/auth/register",
        json={
            "name": "Password Changer",
            "email": "changer@test.io",
            "password": "InitialPassword123!",
        },
    )
    assert reg.status_code == 201

    # 2. Login to get token
    login_res = await client.post(
        "/auth/login",
        json={"email": "changer@test.io", "password": "InitialPassword123!"},
    )
    assert login_res.status_code == 200
    old_token = login_res.json()["data"]["token"]
    headers = {"Authorization": f"Bearer {old_token}"}

    # 3. Change password with incorrect current password -> 401
    bad_change = await client.post(
        "/auth/change-password",
        headers=headers,
        json={"currentPassword": "WrongCurrent123!", "newPassword": "NewPassword456!"},
    )
    assert bad_change.status_code == 401

    # 4. Change password with same new password as current -> 422
    same_change = await client.post(
        "/auth/change-password",
        headers=headers,
        json={"currentPassword": "InitialPassword123!", "newPassword": "InitialPassword123!"},
    )
    assert same_change.status_code == 422

    # 5. Successfully change password
    good_change = await client.post(
        "/auth/change-password",
        headers=headers,
        json={"currentPassword": "InitialPassword123!", "newPassword": "BrandNewPassword456!"},
    )
    assert good_change.status_code == 200
    assert good_change.json()["data"]["success"] is True

    # 6. Old token is now revoked
    revoked_check = await client.get("/auth/me", headers=headers)
    assert revoked_check.status_code == 401

    # 7. Login with old password fails
    old_login = await client.post(
        "/auth/login",
        json={"email": "changer@test.io", "password": "InitialPassword123!"},
    )
    assert old_login.status_code == 401

    # 8. Login with new password succeeds
    new_login = await client.post(
        "/auth/login",
        json={"email": "changer@test.io", "password": "BrandNewPassword456!"},
    )
    assert new_login.status_code == 200


@pytest.mark.asyncio
async def test_cookie_authentication_and_csrf_protection(client: AsyncClient):
    # 1. Login to get cookies
    login_res = await client.post(
        "/auth/login",
        json={"email": "jason.rivera@acmesecurity.io", "password": "SecretPassword123!"},
    )
    assert login_res.status_code == 200
    access_cookie = login_res.cookies.get("access_token")
    csrf_cookie = login_res.cookies.get("csrf_token")
    assert access_cookie is not None
    assert csrf_cookie is not None

    cookies = {"access_token": access_cookie, "csrf_token": csrf_cookie}

    # 2. GET request with access_token cookie succeeds without CSRF header (safe method)
    get_me_res = await client.get("/auth/me", cookies=cookies)
    assert get_me_res.status_code == 200

    # 3. Mutating request (POST /auth/change-password) with cookie but MISSING X-CSRF-Token is blocked with 403
    csrf_fail_res = await client.post(
        "/auth/change-password",
        cookies=cookies,
        json={"currentPassword": "SecretPassword123!", "newPassword": "AnotherPassword456!"},
    )
    assert csrf_fail_res.status_code == 403
    assert "csrf" in csrf_fail_res.json()["message"].lower()

    # 4. Mutating request with cookie AND matching X-CSRF-Token header succeeds
    csrf_success_res = await client.post(
        "/auth/change-password",
        cookies=cookies,
        headers={"X-CSRF-Token": csrf_cookie},
        json={"currentPassword": "SecretPassword123!", "newPassword": "SecretPassword123!"},  # validation error after passing CSRF
    )
    # The CSRF barrier was passed, response is 422 because new == current
    assert csrf_success_res.status_code == 422


@pytest.mark.asyncio
async def test_admin_user_management(client: AsyncClient, admin_headers: dict, assessor_headers: dict, viewer_headers: dict):
    # 1. Non-admin (assessor, viewer) cannot list users -> 403
    res_assessor = await client.get("/users", headers=assessor_headers)
    assert res_assessor.status_code == 403

    res_viewer = await client.get("/users", headers=viewer_headers)
    assert res_viewer.status_code == 403

    # 2. Admin can list users -> 200
    res_admin = await client.get("/users", headers=admin_headers)
    assert res_admin.status_code == 200
    body = res_admin.json()
    assert len(body["data"]) >= 3
    assert body["total"] >= 3

    # 3. Admin can get specific user by id
    user_id = body["data"][0]["id"]
    get_res = await client.get(f"/users/{user_id}", headers=admin_headers)
    assert get_res.status_code == 200
    assert get_res.json()["data"]["id"] == user_id

    # 4. Admin updates user role (promote viewer u-003 to ASSESSOR)
    role_update = await client.patch(
        "/users/u-003/role",
        headers=admin_headers,
        json={"role": "ASSESSOR"},
    )
    assert role_update.status_code == 200
    assert role_update.json()["data"]["role"] == "security_assessor"

    # 5. Admin updates user status (deactivate u-003)
    status_update = await client.patch(
        "/users/u-003/status",
        headers=admin_headers,
        json={"isActive": False},
    )
    assert status_update.status_code == 200
    assert status_update.json()["data"]["isActive"] is False

    # 6. Deactivated user cannot login
    deactivated_login = await client.post(
        "/auth/login",
        json={"email": "viewer@acmesecurity.io", "password": "ViewerPassword123!"},
    )
    assert deactivated_login.status_code == 401
    assert "deactivated" in deactivated_login.json()["message"].lower()

    # 7. Safeguard: Admin cannot deactivate their own account
    self_deactivate = await client.patch(
        "/users/u-002/status",
        headers=admin_headers,
        json={"isActive": False},
    )
    assert self_deactivate.status_code == 403
    assert "cannot deactivate" in self_deactivate.json()["message"].lower()

    # 8. Safeguard: Admin cannot demote the last remaining active admin
    demote_admin = await client.patch(
        "/users/u-002/role",
        headers=admin_headers,
        json={"role": "VIEWER"},
    )
    assert demote_admin.status_code == 403
    assert "last remaining active administrator" in demote_admin.json()["message"].lower()

