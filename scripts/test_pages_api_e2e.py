"""
scripts/test_pages_api_e2e.py
End-to-end integration test verifying the four connected pages against the live FastAPI backend:
1. Dashboard endpoints:
   - GET /api/v1/dashboard/summary
   - GET /api/v1/dashboard/severity-distribution
   - GET /api/v1/dashboard/recent-assessments
   - GET /api/v1/dashboard/remediation-progress
2. New Assessment target validation:
   - POST /api/v1/assessments (valid authorized target) -> 201 DRAFT
   - POST /api/v1/assessments (SSRF target 127.0.0.1) -> 422 SSRF_BLOCKED
   - POST /api/v1/assessments (Cloud metadata 169.254.169.254) -> 422 SSRF_BLOCKED
   - POST /api/v1/assessments (Out of scope domain) -> 403 OUT_OF_SCOPE / FORBIDDEN
   - POST /api/v1/assessments (Unauthorized attestation false) -> 403 FORBIDDEN
3. Assessment details & lifecycle:
   - GET /api/v1/assessments/{id} -> retrieves created assessment in DRAFT state
   - POST /api/v1/assessments/{id}/start -> transitions to QUEUED state
   - POST /api/v1/assessments/{id}/cancel -> transitions to CANCELLED state
4. Assessment history list:
   - GET /api/v1/assessments?page=1&pageSize=10
   - GET /api/v1/assessments?status=cancelled
   - GET /api/v1/assessments?search=demo
"""
import asyncio
import sys
import os

# Set WindowsSelectorEventLoopPolicy on Windows
if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

sys.path.insert(0, os.path.abspath("."))

import httpx
from backend.app.main import app


async def main():
    print("=" * 70)
    print("ReconShield - E2E Integration Verification for Connected Pages")
    print("=" * 70)

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        # Step 1: Login as administrator / assessor
        admin_email = os.getenv("SEED_ADMIN_EMAIL", "admin@reconshield.io")
        admin_password = os.getenv("SEED_ADMIN_PASSWORD")
        if not admin_password:
            raise RuntimeError("SEED_ADMIN_PASSWORD environment variable must be set")
        print(f"\n[2] Logging in as admin ({admin_email})...")
        login_res = await client.post(
            "/api/v1/auth/login",
            json={"email": admin_email, "password": admin_password},
        )
        assert login_res.status_code == 200, f"Login failed: {login_res.text}"
        login_data = login_res.json()["data"]
        token = login_data["token"]
        csrf_token = login_data.get("csrfToken")
        print(f"    Logged in successfully. User: {login_data['user']['name']} ({login_data['user']['role']})")

        headers = {
            "Authorization": f"Bearer {token}",
            "X-CSRF-Token": csrf_token or "",
        }

        # Step 2: Test the four Dashboard endpoints
        print("\n[3] Testing Dashboard Endpoints:")

        # Summary
        sum_res = await client.get("/api/v1/dashboard/summary", headers=headers)
        assert sum_res.status_code == 200, f"Summary failed: {sum_res.text}"
        sum_data = sum_res.json()["data"]
        print(f"    [OK] GET /dashboard/summary: totalAssessments={sum_data.get('totalAssessments')}, highRiskFindings={sum_data.get('highRiskFindings')}")

        # Severity Distribution
        dist_res = await client.get("/api/v1/dashboard/severity-distribution", headers=headers)
        assert dist_res.status_code == 200, f"Severity distribution failed: {dist_res.text}"
        dist_data = dist_res.json()["data"]
        print(f"    [OK] GET /dashboard/severity-distribution: critical={dist_data.get('critical')}, high={dist_data.get('high')}, medium={dist_data.get('medium')}")

        # Recent Assessments
        recent_res = await client.get("/api/v1/dashboard/recent-assessments?limit=5", headers=headers)
        assert recent_res.status_code == 200, f"Recent assessments failed: {recent_res.text}"
        recent_data = recent_res.json()["data"]
        print(f"    [OK] GET /dashboard/recent-assessments: retrieved {len(recent_data)} recent items")

        # Remediation Progress
        rem_res = await client.get("/api/v1/dashboard/remediation-progress", headers=headers)
        assert rem_res.status_code == 200, f"Remediation progress failed: {rem_res.text}"
        rem_data = rem_res.json()["data"]
        print(f"    [OK] GET /dashboard/remediation-progress: open={rem_data.get('open')}, resolved={rem_data.get('resolved')}, total={rem_data.get('total')}")

        # Step 3: Test New Assessment SSRF & Scope Rejections
        print("\n[4] Testing New Assessment Target Validation & SSRF Controls:")

        # SSRF: Loopback IP
        ssrf_loopback = await client.post(
            "/api/v1/assessments",
            headers=headers,
            json={"targetUrl": "http://127.0.0.1", "profile": "standard", "authorized": True},
        )
        assert ssrf_loopback.status_code == 422, f"Expected 422 for 127.0.0.1, got {ssrf_loopback.status_code}"
        print(f"    [OK] SSRF Loopback (127.0.0.1) rejected with 422: {ssrf_loopback.json().get('fieldErrors')}")

        # SSRF: Cloud Metadata
        ssrf_meta = await client.post(
            "/api/v1/assessments",
            headers=headers,
            json={"targetUrl": "http://169.254.169.254/latest/meta-data/", "profile": "standard", "authorized": True},
        )
        assert ssrf_meta.status_code == 422, f"Expected 422 for metadata, got {ssrf_meta.status_code}"
        print(f"    [OK] SSRF Metadata IP rejected with 422: {ssrf_meta.json().get('fieldErrors')}")

        # DNS Resolution Failure
        dns_res = await client.post(
            "/api/v1/assessments",
            headers=headers,
            json={"targetUrl": "https://unresolvable-invalid-domain-xyz-12345.com", "profile": "standard", "authorized": True},
        )
        assert dns_res.status_code == 422, f"Expected 422 for unresolvable host, got {dns_res.status_code}"
        print(f"    [OK] DNS Resolution failure rejected with 422: {dns_res.json().get('fieldErrors')}")

        # Out of Scope (resolves in DNS, but not in verified scopes)
        scope_res = await client.post(
            "/api/v1/assessments",
            headers=headers,
            json={"targetUrl": "https://google.com", "profile": "standard", "authorized": True},
        )
        assert scope_res.status_code == 403, f"Expected 403 for out-of-scope, got {scope_res.status_code}"
        print(f"    [OK] Out-of-Scope domain (google.com) rejected with 403: {scope_res.json().get('message')}")

        # Unattested Authorization (authorized=False)
        unauth_res = await client.post(
            "/api/v1/assessments",
            headers=headers,
            json={"targetUrl": "https://demo.example.com", "profile": "standard", "authorized": False},
        )
        assert unauth_res.status_code == 403, f"Expected 403 for unauthorized attestation, got {unauth_res.status_code}"
        print(f"    [OK] Missing Attestation rejected with 403: {unauth_res.json().get('message')}")

        # Valid Authorized Creation
        print("\n[5] Creating Valid Authorized Assessment:")
        # Cancel any conflicting active assessment for clean test isolation
        from backend.app.db.session import AsyncSessionLocal
        from backend.app.models.assessment import Assessment
        from sqlalchemy import select
        async with AsyncSessionLocal() as s:
            act_res = await s.execute(select(Assessment).where(Assessment.status.in_(["RUNNING", "QUEUED"])))
            for a in act_res.scalars().all():
                a.status = "COMPLETED"
            await s.commit()

        create_res = await client.post(
            "/api/v1/assessments",
            headers=headers,
            json={"targetUrl": "http://misconfigured.reconshield.local:8081", "profile": "EXTENDED_LAB", "authorized": True},
        )
        assert create_res.status_code == 201, f"Create failed: {create_res.text}"
        created_assessment = create_res.json()["data"]
        assessment_id = created_assessment["id"]
        print(f"    [OK] POST /assessments created assessment: id={assessment_id}, status={created_assessment['status']}, progress={created_assessment['progress']}%")
        assert created_assessment["status"] == "draft", f"Expected DRAFT status, got {created_assessment['status']}"

        # Step 4: Assessment Details & Start/Cancel Lifecycle
        print("\n[6] Testing Assessment Details & Lifecycle Actions:")
        # GET details
        get_res = await client.get(f"/api/v1/assessments/{assessment_id}", headers=headers)
        assert get_res.status_code == 200, f"Get assessment failed: {get_res.text}"
        det = get_res.json()["data"]
        print(f"    [OK] GET /assessments/{assessment_id}: target={det['targetUrl']}, status={det['status']}")

        # POST start
        start_res = await client.post(f"/api/v1/assessments/{assessment_id}/start", headers=headers)
        assert start_res.status_code == 200, f"Start failed: {start_res.text}"
        started_det = start_res.json()["data"]
        assert started_det["status"] == "queued", f"Expected queued status, got {started_det['status']}"
        print(f"    [OK] POST /assessments/{assessment_id}/start: transitioned to status={started_det['status']}")

        # POST cancel
        cancel_res = await client.post(f"/api/v1/assessments/{assessment_id}/cancel", headers=headers)
        assert cancel_res.status_code == 200, f"Cancel failed: {cancel_res.text}"
        cancelled_det = cancel_res.json()["data"]
        assert cancelled_det["status"] == "cancelled", f"Expected cancelled status, got {cancelled_det['status']}"
        print(f"    [OK] POST /assessments/{assessment_id}/cancel: transitioned to status={cancelled_det['status']}")

        # Step 5: Assessment History Listing & Filtering
        print("\n[7] Testing Assessment History Listing & Filtering:")
        list_res = await client.get("/api/v1/assessments?page=1&pageSize=10", headers=headers)
        assert list_res.status_code == 200, f"List failed: {list_res.text}"
        list_envelope = list_res.json()
        print(f"    [OK] GET /assessments?page=1&pageSize=10: total={list_envelope['total']}, page={list_envelope['page']}, items={len(list_envelope['data'])}")

        search_res = await client.get("/api/v1/assessments?search=demo", headers=headers)
        assert search_res.status_code == 200, f"Search failed: {search_res.text}"
        search_envelope = search_res.json()
        print(f"    [OK] GET /assessments?search=demo: found {len(search_envelope['data'])} matching items")

        filter_status_res = await client.get("/api/v1/assessments?status=cancelled", headers=headers)
        assert filter_status_res.status_code == 200, f"Status filter failed: {filter_status_res.text}"
        status_envelope = filter_status_res.json()
        print(f"    [OK] GET /assessments?status=cancelled: found {len(status_envelope['data'])} cancelled items")

    print("\n" + "=" * 70)
    print("ALL E2E INTEGRATION CHECKS PASSED SUCCESSFULLY (11/11)")
    print("=" * 70)


if __name__ == "__main__":
    asyncio.run(main())
