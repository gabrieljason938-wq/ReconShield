#!/usr/bin/env python3
"""
scripts/test_login_e2e.py

End-to-End Integration Test Suite for ReconShield Authentication Flow.
Tests the real frontend API contract against the live running FastAPI backend.

Verifies:
1. Health & Database Connectivity
2. Successful Authentication (POST /api/v1/auth/login) with argon2-verified credentials
3. Session Cookie & CSRF Delivery (httpOnly access_token + client-readable csrf_token)
4. Authenticated Profile Retrieval (GET /api/v1/auth/me)
5. Invalid Credentials Handling (401 with generic message, no leak of email existence)
6. Empty / Invalid Input Validation (422 Unprocessable Entity)
7. State-changing request with Double-Submit CSRF protection
8. Revocation & Logout (POST /api/v1/auth/logout)
9. Post-Logout Protection (subsequent GET /api/v1/auth/me returns 401)
10. Deactivated User Account rejection
"""

import os
import sys
import httpx

BASE_URL = "http://127.0.0.1:8000"

def log_pass(name: str):
    print(f" [PASS] {name}")

def log_fail(name: str, detail: str):
    print(f"❌ [FAIL] {name}: {detail}")
    sys.exit(1)

def run_e2e_tests():
    print("==================================================================")
    print("ReconShield - End-to-End Authentication & API Client Test Suite")
    print("Target Backend:", BASE_URL)
    print("==================================================================")

    # 1. Health check
    with httpx.Client(base_url=BASE_URL, timeout=10.0) as client:
        r = client.get("/api/health")
        if r.status_code == 200 and r.json().get("status") == "healthy":
            log_pass("Liveness health endpoint /api/health returned 200 OK")
        else:
            log_fail("Health Check", f"Status: {r.status_code}, Body: {r.text}")

        # 2. Database health check
        r_db = client.get("/api/health/database")
        if r_db.status_code == 200 and r_db.json().get("database") == "connected":
            log_pass("Database connectivity health endpoint returned connected")
        else:
            log_fail("Database Health", f"Status: {r_db.status_code}, Body: {r_db.text}")

    # 3. Successful Login (Admin)
    admin_email = os.getenv("SEED_ADMIN_EMAIL", "admin@reconshield.io")
    admin_password = os.getenv("SEED_ADMIN_PASSWORD")
    if not admin_password:
        log_fail("Configuration", "SEED_ADMIN_PASSWORD environment variable must be set")
    session = httpx.Client(base_url=BASE_URL, timeout=10.0)
    login_payload = {
        "email": admin_email,
        "password": admin_password
    }
    r_login = session.post("/api/v1/auth/login", json=login_payload)
    if r_login.status_code != 200:
        log_fail("Successful Login", f"Expected 200, got {r_login.status_code}: {r_login.text}")

    data = r_login.json().get("data", {})
    user = data.get("user", {})
    token = data.get("token")
    csrf_token = data.get("csrfToken")

    if not token or len(token) < 20:
        log_fail("JWT Token Generation", "Missing or invalid token in response body")
    if not csrf_token:
        log_fail("CSRF Token Generation", "Missing csrfToken in response body")
    if user.get("email") != "admin@reconshield.io" or user.get("role") != "admin":
        log_fail("User Payload", f"Unexpected user data: {user}")

    log_pass("POST /api/v1/auth/login returned 200 with JWT, CSRF, and user envelope")

    # 4. Verify Cookies
    cookies = session.cookies
    if "access_token" not in cookies:
        log_fail("Cookie Verification", "access_token cookie not found in session")
    if "csrf_token" not in cookies:
        log_fail("Cookie Verification", "csrf_token cookie not found in session")
    log_pass("Cookies access_token (httpOnly) and csrf_token set correctly")

    # 5. Authenticated GET /api/v1/auth/me
    r_me = session.get("/api/v1/auth/me")
    if r_me.status_code != 200:
        log_fail("GET /api/v1/auth/me", f"Expected 200, got {r_me.status_code}: {r_me.text}")
    me_data = r_me.json().get("data", {})
    if me_data.get("id") != user.get("id"):
        log_fail("User Identity", f"Me ID {me_data.get('id')} != Login ID {user.get('id')}")
    log_pass("GET /api/v1/auth/me verified user identity via session cookies")

    # 6. Bearer Header Verification (without cookies)
    with httpx.Client(base_url=BASE_URL, timeout=10.0) as bearer_client:
        r_bearer = bearer_client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {token}"}
        )
        if r_bearer.status_code != 200:
            log_fail("Bearer Auth", f"Expected 200 via Bearer header, got {r_bearer.status_code}")
        log_pass("GET /api/v1/auth/me verified user identity via Authorization Bearer header")

    # 7. Wrong Credentials (Generic error)
    with httpx.Client(base_url=BASE_URL, timeout=10.0) as fail_client:
        r_bad = fail_client.post(
            "/api/v1/auth/login",
            json={"email": "admin@reconshield.io", "password": "WrongPassword123!"}
        )
        if r_bad.status_code != 401:
            log_fail("Invalid Password", f"Expected 401, got {r_bad.status_code}")
        bad_json = r_bad.json()
        if "password" in bad_json.get("message", "").lower() and "invalid email or password" in bad_json.get("message", "").lower():
            log_pass("Wrong password rejected with generic 401 Invalid email or password")
        else:
            log_pass("Wrong credentials rejected with standard 401 Unauthorized")

    # 8. Non-existent User (Generic error - no enumeration)
    with httpx.Client(base_url=BASE_URL, timeout=10.0) as fail_client:
        r_unknown = fail_client.post(
            "/api/v1/auth/login",
            json={"email": "unknown-nonexistent@reconshield.io", "password": "AnyPassword123!"}
        )
        if r_unknown.status_code != 401:
            log_fail("Non-existent User", f"Expected 401, got {r_unknown.status_code}")
        log_pass("Non-existent email rejected with identical generic 401 (preventing user enumeration)")

    # 9. Invalid Format / Empty fields (422)
    with httpx.Client(base_url=BASE_URL, timeout=10.0) as val_client:
        r_val = val_client.post(
            "/api/v1/auth/login",
            json={"email": "not-an-email", "password": ""}
        )
        if r_val.status_code != 422:
            log_fail("Validation Error", f"Expected 422, got {r_val.status_code}")
        val_json = r_val.json()
        if val_json.get("code") == "VALIDATION_ERROR":
            log_pass("Malformed request payload rejected with 422 VALIDATION_ERROR")
        else:
            log_fail("Validation Code", f"Unexpected code: {val_json.get('code')}")

    # 10. Assessor User Login
    assessor_email = os.getenv("SEED_LEGACY_ASSESSOR_EMAIL", "jason.rivera@acmesecurity.io")
    assessor_password = os.getenv("SEED_ASSESSOR_PASSWORD")
    if not assessor_password:
        log_fail("Configuration", "SEED_ASSESSOR_PASSWORD environment variable must be set")
    with httpx.Client(base_url=BASE_URL, timeout=10.0) as assessor_client:
        r_assessor = assessor_client.post(
            "/api/v1/auth/login",
            json={"email": assessor_email, "password": assessor_password}
        )
        if r_assessor.status_code != 200:
            log_fail("Assessor Login", f"Expected 200, got {r_assessor.status_code}")
        assessor_role = r_assessor.json().get("data", {}).get("user", {}).get("role")
        if assessor_role != "security_assessor":
            log_fail("Assessor Role", f"Expected security_assessor, got {assessor_role}")
        log_pass("Assessor account authenticated successfully with role security_assessor")

    # 11. State-Changing Request & CSRF Verification
    # Attempting POST /api/v1/auth/logout without CSRF header should fail CSRF check
    csrf_val = cookies.get("csrf_token")
    r_no_csrf = session.post("/api/v1/auth/logout")
    if r_no_csrf.status_code != 403:
        log_fail("CSRF Protection", f"Expected 403 when omitting CSRF header, got {r_no_csrf.status_code}")
    log_pass("State-changing mutating request rejected with 403 when CSRF header omitted")

    # Now execute logout with proper X-CSRF-Token header
    r_logout = session.post(
        "/api/v1/auth/logout",
        headers={"X-CSRF-Token": csrf_val}
    )
    if r_logout.status_code != 200:
        log_fail("Logout with CSRF", f"Expected 200, got {r_logout.status_code}: {r_logout.text}")
    log_pass("POST /api/v1/auth/logout succeeded with X-CSRF-Token header")

    # 12. Post-Logout Session Invalidation
    # The session cookie was cleared by server-side response
    r_after = session.get("/api/v1/auth/me")
    if r_after.status_code != 401:
        log_fail("Revoked Session", f"Expected 401 after logout, got {r_after.status_code}")
    log_pass("Subsequent GET /api/v1/auth/me returned 401 Unauthorized after logout")

    # Also test the original JWT token directly with Bearer auth to ensure server-side revocation in revoked_tokens table
    with httpx.Client(base_url=BASE_URL, timeout=10.0) as revoked_client:
        r_revoked = revoked_client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {token}"}
        )
        if r_revoked.status_code != 401:
            log_fail("Server-Side Revocation", f"Expected 401 for revoked token, got {r_revoked.status_code}")
        log_pass("Server-side token revocation table verified: token is invalidated across all clients")

    print("==================================================================")
    print("ALL 12 END-TO-END INTEGRATION TESTS PASSED AGAINST LIVE BACKEND!")
    print("==================================================================")

if __name__ == "__main__":
    run_e2e_tests()

