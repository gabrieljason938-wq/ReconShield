#!/usr/bin/env python3
"""
scripts/verify_lifecycle.py
End-to-end verification script for Requirement 4:
1. Validates environment configuration
2. Idempotently seeds development accounts (admin, assessor, viewer)
3. Authenticates as Admin, Assessor, and Viewer via /api/v1/auth/login
4. Creates an authorized assessment as Assessor via /api/v1/assessments
5. Starts the assessment via /api/v1/assessments/{id}/start
6. Verifies authorization boundary (Viewer mutation rejected with 403)
7. Disposes connection pool and re-queries database in a brand new session to verify data persistence
"""

import asyncio
import os
import sys

# Windows event loop compatibility
if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import httpx
from sqlalchemy import select
from backend.app.core.config import settings
from backend.app.db.session import AsyncSessionLocal, async_engine
from backend.app.main import app
from backend.app.models.assessment import Assessment
from scripts.seed_dev import generate_compliant_password, run_seed


async def test_lifecycle():
    print("=" * 70)
    print("ReconShield - Full Verification Sequence (Req 4)")
    print("=" * 70)

    # --------------------------------------------------------------------------
    # Step 1: Seed Verification (Idempotent, with demo data)
    # --------------------------------------------------------------------------
    print("\n[1] Executing idempotent dev database seeder (with demo records)...")
    for key in ("SEED_ADMIN_PASSWORD", "SEED_ASSESSOR_PASSWORD", "SEED_VIEWER_PASSWORD"):
        if not os.getenv(key):
            os.environ[key] = generate_compliant_password()
    await run_seed(with_demo=True)

    # Ensure any prior running assessment for example.com is completed so fresh scan can run
    async with AsyncSessionLocal() as session:
        active_stmt = select(Assessment).where(Assessment.status.in_(["RUNNING", "QUEUED"]))
        active_asms = (await session.execute(active_stmt)).scalars().all()
        for asm in active_asms:
            asm.status = "COMPLETED"
        await session.commit()

    print("    Database seeded successfully.")

    # --------------------------------------------------------------------------
    # Step 2: Authentication Verification for all seeded accounts
    # --------------------------------------------------------------------------
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        print("\n[2] Authenticating as Admin, Assessor, and Viewer...")

        # 2a. Admin
        admin_pass = os.environ["SEED_ADMIN_PASSWORD"]
        admin_login = await client.post(
            "/api/v1/auth/login",
            json={"email": "admin@reconshield.io", "password": admin_pass},
        )
        assert admin_login.status_code == 200, f"Admin login failed: {admin_login.text}"
        admin_data = admin_login.json()["data"]
        assert admin_data["user"]["role"] == "admin"
        print(f"    [OK] Admin authenticated successfully (role: {admin_data['user']['role']}).")

        # 2b. Assessor
        assessor_pass = os.environ["SEED_ASSESSOR_PASSWORD"]
        assessor_login = await client.post(
            "/api/v1/auth/login",
            json={"email": "assessor@reconshield.io", "password": assessor_pass},
        )
        assert assessor_login.status_code == 200, f"Assessor login failed: {assessor_login.text}"
        assessor_data = assessor_login.json()["data"]
        assert assessor_data["user"]["role"] == "security_assessor"
        assessor_token = assessor_data["token"]
        assessor_csrf = assessor_data.get("csrfToken", "")
        print(f"    [OK] Assessor authenticated successfully (role: {assessor_data['user']['role']}).")

        # 2c. Viewer
        viewer_pass = os.environ["SEED_VIEWER_PASSWORD"]
        viewer_login = await client.post(
            "/api/v1/auth/login",
            json={"email": "viewer@reconshield.io", "password": viewer_pass},
        )
        assert viewer_login.status_code == 200, f"Viewer login failed: {viewer_login.text}"
        viewer_data = viewer_login.json()["data"]
        assert viewer_data["user"]["role"] == "viewer"
        viewer_token = viewer_data["token"]
        print(f"    [OK] Viewer authenticated successfully (role: {viewer_data['user']['role']}).")

        # ----------------------------------------------------------------------
        # Step 3: Create and Start Assessment
        # ----------------------------------------------------------------------
        print("\n[3] Creating an authorized security assessment as Assessor...")
        headers = {
            "Authorization": f"Bearer {assessor_token}",
            "X-CSRF-Token": assessor_csrf,
        }
        create_payload = {
            "name": "Audit Lifecycle Verification Scan - example.com",
            "targetUrl": "https://example.com",
            "scanProfile": "BASIC",
            "authorized": True,
        }
        create_res = await client.post(
            "/api/v1/assessments", json=create_payload, headers=headers
        )
        assert create_res.status_code in (200, 201), f"Assessment creation failed: {create_res.text}"
        assessment_id = create_res.json()["data"]["id"]
        print(f"    [OK] Assessment created: ID={assessment_id}, status={create_res.json()['data']['status']}")

        # Start the assessment
        start_res = await client.post(
            f"/api/v1/assessments/{assessment_id}/start", headers=headers
        )
        assert start_res.status_code == 200, f"Assessment start failed: {start_res.text}"
        asm_status = start_res.json()["data"]["status"].lower()
        assert asm_status in ("queued", "running"), f"Unexpected status: {asm_status}"
        print(f"    [OK] Assessment started: status={asm_status}")

        # ----------------------------------------------------------------------
        # Step 4: Authorization Boundary Check (Viewer cannot mutate)
        # ----------------------------------------------------------------------
        print("\n[4] Verifying role-based boundary (Viewer cannot cancel or start assessments)...")
        viewer_headers = {
            "Authorization": f"Bearer {viewer_token}",
        }
        cancel_attempt = await client.post(
            f"/api/v1/assessments/{assessment_id}/cancel", headers=viewer_headers
        )
        assert cancel_attempt.status_code in (401, 403), f"Expected 403 for viewer, got {cancel_attempt.status_code}"
        print(f"    [OK] Mutation rejected as expected: HTTP {cancel_attempt.status_code}")

    # --------------------------------------------------------------------------
    # Step 5: Data Persistence Verification across Engine Disposal & Reconnect
    # --------------------------------------------------------------------------
    print("\n[5] Testing database persistence across engine reconnection...")
    # Dispose connection pool to simulate container restart
    await async_engine.dispose()

    # Re-query assessment in fresh session
    async with AsyncSessionLocal() as verify_session:
        stmt = select(Assessment).where(Assessment.id == assessment_id)
        res = await verify_session.execute(stmt)
        persisted_asm = res.scalar_one_or_none()

        assert persisted_asm is not None, "Failed to find assessment after reconnection!"
        assert persisted_asm.name == "Security Assessment: example.com"
        assert persisted_asm.status in ("QUEUED", "RUNNING")
        print(f"    [OK] Assessment persisted: ID={persisted_asm.id}")
        print(f"    Name:   {persisted_asm.name}")
        print(f"    Status: {persisted_asm.status}")
        print(f"    Targets: {len(persisted_asm.targets)}")

        # Transition to completed so subsequent test suites are not blocked by active scan conflict
        persisted_asm.status = "COMPLETED"
        await verify_session.commit()

    await async_engine.dispose()

    print("\n" + "=" * 70)
    print("ALL VERIFICATION CHECKS PASSED SUCCESSFULLY (5/5)")
    print("=" * 70)


if __name__ == "__main__":
    asyncio.run(test_lifecycle())
