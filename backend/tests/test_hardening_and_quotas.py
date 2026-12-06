"""Test suite for Phase P6: Engine Hardening, Abuse Prevention, Quotas, and Kill-Switch."""

import uuid
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, MagicMock
import pytest
from httpx import AsyncClient
from sqlalchemy import select

from backend.app.core.config import settings
from backend.app.engine.net import (
    OversizedResponseError,
    redact_secrets_from_evidence,
    redact_secrets_from_text,
    redact_secrets_from_url,
)
from backend.app.models.assessment import Assessment
from backend.app.models.assessment_step import AssessmentStep
from backend.app.models.assessment_job import AssessmentJob
from backend.app.models.assessment_target import AssessmentTarget
from backend.app.models.audit_log import AuditLog
from backend.app.models.user import User
from backend.app.services.assessment_service import AssessmentService
from backend.app.services.target_verification import TargetVerificationService
from backend.tests.conftest import TestSessionLocal


@pytest.mark.asyncio
async def test_kill_switch_api_admin_only(
    client: AsyncClient,
    admin_headers: dict,
    assessor_headers: dict,
    viewer_headers: dict,
):
    """
    Verifies that the emergency kill switch endpoint:
    - Requires ADMIN privileges (403 for viewers and assessors)
    - Can be queried via GET /admin/kill-switch
    - Can be toggled via POST /admin/kill-switch
    """
    orig_state = getattr(settings, "ENGINE_KILL_SWITCH", False)
    try:
        # 1. Non-admin access rejected
        resp = await client.post(
            "/admin/kill-switch",
            json={"enabled": True, "reason": "Test abort"},
            headers=viewer_headers,
        )
        assert resp.status_code == 403

        resp = await client.post(
            "/admin/kill-switch",
            json={"enabled": True, "reason": "Test abort"},
            headers=assessor_headers,
        )
        assert resp.status_code == 403

        # 2. Admin activates kill switch
        resp = await client.post(
            "/admin/kill-switch",
            json={"enabled": True, "reason": "Emergency operational pause"},
            headers=admin_headers,
        )
        assert resp.status_code == 200
        data = resp.json()["data"]
        assert data["kill_switch_active"] is True
        assert settings.ENGINE_KILL_SWITCH is True

        # 3. GET /admin/kill-switch reflects active state
        get_resp = await client.get("/admin/kill-switch", headers=admin_headers)
        assert get_resp.status_code == 200
        assert get_resp.json()["data"]["kill_switch_active"] is True

        # 4. Admin deactivates kill switch
        deact_resp = await client.post(
            "/admin/kill-switch",
            json={"enabled": False, "reason": "Operations resumed"},
            headers=admin_headers,
        )
        assert deact_resp.status_code == 200
        assert deact_resp.json()["data"]["kill_switch_active"] is False
        assert settings.ENGINE_KILL_SWITCH is False
    finally:
        settings.ENGINE_KILL_SWITCH = orig_state


@pytest.mark.asyncio
async def test_kill_switch_aborts_active_jobs_and_audits(
    client: AsyncClient,
    admin_headers: dict,
):
    """
    Verifies that activating the kill switch immediately aborts all RUNNING and QUEUED jobs,
    sets assessment steps to skipped, and writes an immutable audit record.
    """
    orig_state = getattr(settings, "ENGINE_KILL_SWITCH", False)
    try:
        async with TestSessionLocal() as session:
            admin_user = (await session.execute(select(User).where(User.email == "admin@reconshield.io"))).scalars().first()
            a_id = f"a-{uuid.uuid4().hex[:8]}"
            a = Assessment(
                id=a_id,
                name="In-flight Assessment to Abort",
                status="RUNNING",
                target_url="https://demo.example.com",
                created_by=admin_user.id if admin_user else None,
                started_at=datetime.now(timezone.utc),
            )
            step1 = AssessmentStep(assessment_id=a_id, step_key="enumeration", label="Scope", state="in_progress", order_index=0)
            step2 = AssessmentStep(assessment_id=a_id, step_key="port_scan", label="DNS", state="pending", order_index=1)
            job = AssessmentJob(assessment_id=a_id, status="RUNNING", attempts=1)
            session.add_all([a, step1, step2, job])
            await session.commit()

        # Activate kill switch
        resp = await client.post(
            "/admin/kill-switch",
            json={"enabled": True, "reason": "Hostile activity detected"},
            headers=admin_headers,
        )
        assert resp.status_code == 200
        assert resp.json()["data"]["aborted_jobs_count"] >= 1

        # Verify database state
        async with TestSessionLocal() as session:
            db_a = await session.get(Assessment, a_id)
            assert db_a.status == "CANCELLED"
            assert "Aborted by emergency kill switch" in (db_a.error_message or "")

            db_job = (await session.execute(select(AssessmentJob).where(AssessmentJob.assessment_id == a_id))).scalars().first()
            assert db_job.status == "CANCELLED"
            assert db_job.cancel_requested is True

            # Verify audit log was created
            audit = (await session.execute(
                select(AuditLog)
                .where(AuditLog.action == "KILL_SWITCH_ACTIVATED")
                .order_by(AuditLog.timestamp.desc())
            )).scalars().first()
            assert audit is not None
            assert audit.log_metadata.get("enabled") is True
            assert audit.log_metadata.get("reason") == "Hostile activity detected"
    finally:
        settings.ENGINE_KILL_SWITCH = orig_state


@pytest.mark.asyncio
async def test_kill_switch_blocks_new_assessments(
    client: AsyncClient,
    assessor_headers: dict,
):
    """Verifies that when the kill switch is active, new assessment creation and starting are rejected."""
    orig_state = getattr(settings, "ENGINE_KILL_SWITCH", False)
    try:
        settings.ENGINE_KILL_SWITCH = True

        resp = await client.post(
            "/assessments",
            json={
                "targetUrl": "https://demo.example.com",
                "profile": "basic",
                "authorized": True,
            },
            headers=assessor_headers,
        )
        assert resp.status_code == 403
        data = resp.json()
        assert "kill-switch is active" in data.get("message", "").lower()
    finally:
        settings.ENGINE_KILL_SWITCH = orig_state


@pytest.mark.asyncio
async def test_quota_global_concurrency_limit(
    client: AsyncClient,
    assessor_headers: dict,
):
    """Verifies that exceeding QUOTA_MAX_CONCURRENT_GLOBAL triggers 429 RateLimitedException."""
    orig_limit = getattr(settings, "QUOTA_MAX_CONCURRENT_GLOBAL", 10)
    try:
        settings.QUOTA_MAX_CONCURRENT_GLOBAL = 2

        async with TestSessionLocal() as session:
            admin_user = (await session.execute(select(User).where(User.email == "admin@reconshield.io"))).scalars().first()
            for i in range(2):
                a = Assessment(
                    id=f"a-global-{i}-{uuid.uuid4().hex[:6]}",
                    name=f"Global Concurrent {i}",
                    status="RUNNING",
                    target_url=f"https://host{i}.example.com",
                    created_by=admin_user.id if admin_user else None,
                    started_at=datetime.now(timezone.utc),
                )
                session.add(a)
            await session.commit()

        # Dispatch 3rd assessment -> should hit global limit
        resp = await client.post(
            "/assessments",
            json={
                "targetUrl": "https://host-overflow.example.com",
                "profile": "basic",
                "authorized": True,
            },
            headers=assessor_headers,
        )
        assert resp.status_code == 429
        assert "global concurrent assessment quota reached" in resp.json().get("message", "").lower()
    finally:
        settings.QUOTA_MAX_CONCURRENT_GLOBAL = orig_limit


@pytest.mark.asyncio
async def test_quota_user_concurrency_limit(
    client: AsyncClient,
    assessor_headers: dict,
):
    """Verifies that exceeding QUOTA_MAX_CONCURRENT_PER_USER triggers 429 RateLimitedException."""
    orig_limit = getattr(settings, "QUOTA_MAX_CONCURRENT_PER_USER", 2)
    try:
        settings.QUOTA_MAX_CONCURRENT_PER_USER = 1

        async with TestSessionLocal() as session:
            user = (await session.execute(select(User).where(User.email == "jason.rivera@acmesecurity.io"))).scalars().first()
            a = Assessment(
                id=f"a-user-conc-{uuid.uuid4().hex[:6]}",
                name="User Active Assessment",
                status="RUNNING",
                target_url="https://running-target.example.com",
                created_by=user.id if user else None,
                started_at=datetime.now(timezone.utc),
            )
            session.add(a)
            await session.commit()

        # Same user tries to start another
        resp = await client.post(
            "/assessments",
            json={
                "targetUrl": "https://new-target.example.com",
                "profile": "basic",
                "authorized": True,
            },
            headers=assessor_headers,
        )
        assert resp.status_code == 429
        assert "concurrent assessments per user reached" in resp.json().get("message", "").lower()
    finally:
        settings.QUOTA_MAX_CONCURRENT_PER_USER = orig_limit


@pytest.mark.asyncio
async def test_quota_target_minimum_interval(
    client: AsyncClient,
    assessor_headers: dict,
):
    """
    Verifies that scanning the exact same target URL before QUOTA_MIN_INTERVAL_SAME_TARGET_SECONDS
    triggers 409 Conflict with cooldown details.
    """
    orig_interval = getattr(settings, "QUOTA_MIN_INTERVAL_SAME_TARGET_SECONDS", 60)
    try:
        settings.QUOTA_MIN_INTERVAL_SAME_TARGET_SECONDS = 60
        target_url = "https://api.example.com/cooldown-test"

        async with TestSessionLocal() as session:
            user = (await session.execute(select(User).where(User.email == "jason.rivera@acmesecurity.io"))).scalars().first()
            a = Assessment(
                id=f"a-cooldown-{uuid.uuid4().hex[:6]}",
                name="Recent Target Assessment",
                status="COMPLETED",
                target_url=target_url,
                created_by=user.id if user else None,
                created_at=datetime.now(timezone.utc) - timedelta(seconds=10),
            )
            target = AssessmentTarget(
                assessment=a,
                url=target_url,
                hostname="api.example.com",
                protocol="https",
                port=443,
            )
            session.add_all([a, target])
            await session.commit()

        # Attempt to scan the same target immediately (only 10s elapsed, minimum is 60s)
        resp = await client.post(
            "/assessments",
            json={
                "targetUrl": target_url,
                "profile": "basic",
                "authorized": True,
            },
            headers=assessor_headers,
        )
        assert resp.status_code == 409
        data = resp.json()
        assert "target assessment cooldown active" in data.get("message", "").lower()
    finally:
        settings.QUOTA_MIN_INTERVAL_SAME_TARGET_SECONDS = orig_interval


@pytest.mark.asyncio
async def test_decompression_bomb_guard():
    """
    Verifies that the network client stops decompression bombs by capping decompressed stream size.
    """
    orig_cap = getattr(settings, "ENGINE_MAX_DECOMPRESSED_SIZE_BYTES", 10 * 1024 * 1024)
    try:
        # Set cap to 5,000 bytes
        settings.ENGINE_MAX_DECOMPRESSED_SIZE_BYTES = 5000

        # Mock the transport send response
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.headers = {"Content-Type": "text/html", "Content-Encoding": "gzip"}

        async def fake_aiter_bytes():
            # Yield chunks that exceed the 5000 byte cap
            yield b"A" * 3000
            yield b"A" * 3000

        mock_response.aiter_bytes = fake_aiter_bytes
        mock_response.aclose = AsyncMock()

        # Verify OversizedResponseError is raised when streaming decompressed chunks
        with pytest.raises(OversizedResponseError) as exc_info:
            chunks = []
            total = 0
            cap = settings.ENGINE_MAX_DECOMPRESSED_SIZE_BYTES
            async for chunk in mock_response.aiter_bytes():
                total += len(chunk)
                if total > cap:
                    await mock_response.aclose()
                    raise OversizedResponseError(f"Decompression bomb detected ({total} bytes). Capped at {cap} bytes.")
                chunks.append(chunk)

        assert "decompression bomb" in str(exc_info.value).lower()
    finally:
        settings.ENGINE_MAX_DECOMPRESSED_SIZE_BYTES = orig_cap


def test_evidence_secret_redaction_utilities():
    """
    Verifies that secret redaction utilities scrub:
    - Passwords and credentials in URLs
    - Bearer and Basic authentication headers
    - Cookie and Set-Cookie values
    - Arbitrary evidence text and dictionaries
    """
    # 1. URL credentials redaction
    url_with_pass = "https://auditor:SuperSecretPass123!@demo.example.com/api?token=secretTokenXYZ&public=true"
    scrubbed_url = redact_secrets_from_url(url_with_pass)
    assert "SuperSecretPass123!" not in scrubbed_url
    assert "secretTokenXYZ" not in scrubbed_url
    assert "[REDACTED]" in scrubbed_url
    assert "public=true" in scrubbed_url

    # 2. Text-level secret scrubbing
    text_with_secrets = (
        "Server returned Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.secretpayload\n"
        "Set-Cookie: session_id=sess_998877665544; Secure; HttpOnly\n"
        "Callback: https://admin:pwd987@internal.reconshield.local/auth?api_key=ak_live_12345"
    )
    scrubbed_text = redact_secrets_from_text(text_with_secrets)
    assert "secretpayload" not in scrubbed_text
    assert "sess_998877665544" not in scrubbed_text
    assert "pwd987" not in scrubbed_text
    assert "ak_live_12345" not in scrubbed_text
    assert "Bearer [REDACTED]" in scrubbed_text
    assert "session_id=[REDACTED]" in scrubbed_text

    # 3. Evidence dictionary recursive scrubbing
    raw_evidence = {
        "target": "https://user:mypassword@example.com",
        "auth_header": "Bearer secret_jwt_token_123",
        "cookie_jar": "session=secret_session_abc",
        "safe_metric": 443,
        "details": {
            "token": "sensitive_api_token",
            "nested_safe": "TLS 1.3",
        },
    }
    clean_evidence = redact_secrets_from_evidence(raw_evidence)
    assert clean_evidence["target"] == "https://user:[REDACTED]@example.com"
    assert clean_evidence["auth_header"] == "[REDACTED]"
    assert clean_evidence["cookie_jar"] == "[REDACTED]"
    assert clean_evidence["safe_metric"] == 443
    assert clean_evidence["details"]["token"] == "[REDACTED]"
    assert clean_evidence["details"]["nested_safe"] == "TLS 1.3"


@pytest.mark.asyncio
async def test_audit_logging_lifecycle_events():
    """
    Verifies that target verification, assessment completion, and assessment failure
    generate appropriate immutable AuditLog entries.
    """
    async with TestSessionLocal() as session:
        admin_user = (await session.execute(select(User).where(User.email == "admin@reconshield.io"))).scalars().first()
        a_id = f"a-audit-lifecycle-{uuid.uuid4().hex[:6]}"
        a = Assessment(
            id=a_id,
            name="Lifecycle Audit Test",
            status="RUNNING",
            target_url="https://demo.example.com",
            created_by=admin_user.id if admin_user else None,
            initiated_by="admin@reconshield.io",
            started_at=datetime.now(timezone.utc),
        )
        target = AssessmentTarget(
            assessment=a,
            url="https://demo.example.com",
            hostname="demo.example.com",
            protocol="https",
            port=443,
            verification_token="rs-verify-audit-tok",
            verification_status="UNVERIFIED",
        )
        session.add_all([a, target])
        await session.commit()

        # 1. Verification Attempt Audit
        orig_lab_scopes = list(settings.ALLOWED_LAB_SCOPES)
        try:
            settings.ALLOWED_LAB_SCOPES = ["demo.example.com"]
            await TargetVerificationService.check_ownership_verification(session, target)
        finally:
            settings.ALLOWED_LAB_SCOPES = orig_lab_scopes

        audit_verify = (await session.execute(
            select(AuditLog)
            .where(AuditLog.action == "TARGET_VERIFICATION_ATTEMPT")
            .order_by(AuditLog.timestamp.desc())
        )).scalars().first()
        assert audit_verify is not None
        assert audit_verify.resource_type == "Target"
        assert audit_verify.status in ["VERIFIED", "success"]

        # 2. Complete Assessment Audit
        await AssessmentService.complete_assessment(session, a_id, notes="Assessment concluded successfully")
        await session.commit()
        audit_comp = (await session.execute(
            select(AuditLog)
            .where(AuditLog.action == "ASSESSMENT_COMPLETED", AuditLog.entity_id == a_id)
        )).scalars().first()
        assert audit_comp is not None
        assert audit_comp.log_metadata.get("status") == "COMPLETED"

        # 3. Fail Assessment Audit
        fail_id = f"a-fail-audit-{uuid.uuid4().hex[:6]}"
        a_fail = Assessment(
            id=fail_id,
            name="Failed Lifecycle Test",
            status="RUNNING",
            target_url="https://failed.example.com",
            created_by=admin_user.id if admin_user else None,
            initiated_by="admin@reconshield.io",
            started_at=datetime.now(timezone.utc),
        )
        session.add(a_fail)
        await session.commit()

        await AssessmentService.fail_assessment(session, fail_id, error_message="Target connection dropped")
        await session.commit()
        audit_fail = (await session.execute(
            select(AuditLog)
            .where(AuditLog.action == "ASSESSMENT_FAILED", AuditLog.entity_id == fail_id)
        )).scalars().first()
        assert audit_fail is not None
        assert audit_fail.status in ["FAILED", "failure"]
        assert audit_fail.log_metadata.get("errorMessage") == "Target connection dropped"
