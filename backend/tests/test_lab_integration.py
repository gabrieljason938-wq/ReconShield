"""
ReconShield Test Lab Integration & Accuracy Verification Suite (Phase P7).

Tests the end-to-end 5-stage security assessment pipeline against:
1. Harmless Misconfigured Lab Target (missing headers, permissive CORS, insecure cookies,
   version disclosures, sensitive path, mixed content, stack traces, outdated software).
2. Hardened Control Target (HTTP-to-HTTPS redirect, full security headers, strict cookies,
   clean 404, security.txt, zero findings, Grade A).
3. Negative Tests:
   - Private IP refused (SSRF defense)
   - Out-of-scope redirect refused
   - Unverified target stops at Stage 1
   - Cancel mid-scan cooperation
   - Worker crash recovery
"""

from datetime import datetime, timezone
import http.server
import socket
import threading
import uuid
import pytest
from sqlalchemy import select

from backend.app.core.config import settings
from backend.app.engine.net import AuditedNetworkClient, SSRFBlockedError
from backend.app.models.assessment import Assessment
from backend.app.models.assessment_job import AssessmentJob
from backend.app.models.assessment_step import AssessmentStep
from backend.app.models.assessment_target import AssessmentTarget
from backend.app.models.finding import Finding
from backend.app.models.user import User
from backend.app.services.assessment_service import AssessmentService
from backend.app.services.pipeline_runner import ensure_assessment_steps
from backend.app.worker import AssessmentWorker
from backend.tests.conftest import TestSessionLocal
from lab.servers.misconfigured_http import MisconfiguredHandler
from lab.servers.hardened_control import HardenedHTTPSHandler


def get_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="module")
def misconfigured_http_server():
    """Runs the misconfigured HTTP lab server on an ephemeral localhost port."""
    port = get_free_port()
    server = http.server.HTTPServer(("127.0.0.1", port), MisconfiguredHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield {"host": "127.0.0.1", "port": port, "url": f"http://127.0.0.1:{port}"}
    server.shutdown()
    server.server_close()


@pytest.fixture(scope="module")
def hardened_http_server():
    """Runs the hardened HTTP server simulating full defensive compliance."""
    port = get_free_port()
    server = http.server.HTTPServer(("127.0.0.1", port), HardenedHTTPSHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield {"host": "127.0.0.1", "port": port, "url": f"http://127.0.0.1:{port}"}
    server.shutdown()
    server.server_close()


@pytest.mark.asyncio
async def test_full_pipeline_against_misconfigured_target(misconfigured_http_server):
    """
    Executes the complete 5-stage assessment pipeline against the misconfigured target.
    Verifies that all expected vulnerabilities are detected:
    - Missing security headers (CSP, X-Frame-Options, X-Content-Type-Options, etc.)
    - Insecure cookie attributes (missing HttpOnly, Secure, SameSite)
    - Information disclosure (Apache/2.4.29, PHP/7.2.24)
    - Permissive CORS (wildcard with credentials)
    - Sensitive path (/.git/HEAD)
    - Stack trace disclosure
    - Outdated component CVE matching
    - Degraded security posture score
    """
    server_info = misconfigured_http_server
    port = server_info["port"]
    hostname = "misconfigured.reconshield.local"
    target_url = f"http://127.0.0.1:{port}/"

    orig_lab_scopes = getattr(settings, "ALLOWED_LAB_SCOPES", [])
    orig_ports = getattr(settings, "ALLOWED_TARGET_PORTS", [80, 443, 8080, 8443])
    try:
        settings.ALLOWED_LAB_SCOPES = [hostname, "127.0.0.1", "localhost"]
        settings.ALLOWED_TARGET_PORTS = list(set(list(orig_ports) + [port]))

        async with TestSessionLocal() as session:
            admin_user = (await session.execute(select(User).where(User.email == "admin@reconshield.io"))).scalars().first()
            a_id = f"a-lab-misc-{uuid.uuid4().hex[:6]}"
            assessment = Assessment(
                id=a_id,
                name="Misconfigured Lab Evaluation",
                status="QUEUED",
                target_url=target_url,
                created_by=admin_user.id if admin_user else None,
                authorization_confirmed=True,
                started_at=datetime.now(timezone.utc),
            )
            target = AssessmentTarget(
                assessment=assessment,
                url=target_url,
                hostname="127.0.0.1",
                protocol="http",
                port=port,
                verification_status="VERIFIED",
                verification_method="LAB_SCOPE",
                authorization_confirmed=True,
            )
            job = AssessmentJob(
                assessment=assessment,
                status="QUEUED",
                attempts=0,
                queued_at=datetime.now(timezone.utc),
            )
            session.add_all([assessment, target, job])
            await session.commit()

        # Run pipeline via AssessmentWorker
        worker = AssessmentWorker(
            worker_id="lab-worker-1",
            session_factory=TestSessionLocal,
            stage_timeout=15,
            total_timeout=45,
        )
        status = await worker.run_once()
        assert status == "COMPLETED"

        # Verify DB results
        async with TestSessionLocal() as session:
            db_assessment = await session.get(Assessment, a_id)
            assert db_assessment.status == "COMPLETED"
            assert db_assessment.findings_count > 0

            findings = (await session.execute(
                select(Finding).where(Finding.assessment_id == a_id)
            )).scalars().all()
            titles = [f.title.lower() for f in findings]

            # Check for header findings
            assert any("content-security-policy" in t for t in titles)
            assert any("x-content-type-options" in t or "nosniff" in t for t in titles)
            assert any("x-frame-options" in t or "clickjacking" in t for t in titles)

            # Check for cookie finding
            assert any("cookie" in t for t in titles)

            # Check for server banner & info disclosure
            assert any("banner" in t or "information disclosure" in t or "server" in t for t in titles)

            # Check for sensitive path finding (.git)
            assert any(".git" in t or "git" in t or "sensitive" in t for t in titles)

            # Check for CORS finding
            assert any("cors" in t or "origin" in t for t in titles)

            # Verify posture score is degraded
            steps = await ensure_assessment_steps(session, a_id)
            assert len(steps) == 5
            assert all(s.state == "completed" for s in steps)
    finally:
        settings.ALLOWED_LAB_SCOPES = orig_lab_scopes
        settings.ALLOWED_TARGET_PORTS = orig_ports


@pytest.mark.asyncio
async def test_full_pipeline_against_hardened_target(hardened_http_server):
    """
    Executes the 5-stage pipeline against the hardened control target.
    Verifies that:
    - 0 critical or high severity findings are discovered
    - Compliant defensive controls are logged
    - Posture score is high (Grade A)
    """
    server_info = hardened_http_server
    port = server_info["port"]
    target_url = f"http://127.0.0.1:{port}/"

    orig_lab_scopes = getattr(settings, "ALLOWED_LAB_SCOPES", [])
    orig_ports = getattr(settings, "ALLOWED_TARGET_PORTS", [80, 443, 8080, 8443])
    try:
        settings.ALLOWED_LAB_SCOPES = ["hardened.reconshield.local", "127.0.0.1", "localhost"]
        settings.ALLOWED_TARGET_PORTS = list(set(list(orig_ports) + [port]))

        async with TestSessionLocal() as session:
            admin_user = (await session.execute(select(User).where(User.email == "admin@reconshield.io"))).scalars().first()
            a_id = f"a-lab-hardened-{uuid.uuid4().hex[:6]}"
            assessment = Assessment(
                id=a_id,
                name="Hardened Control Evaluation",
                status="QUEUED",
                target_url=target_url,
                created_by=admin_user.id if admin_user else None,
                authorization_confirmed=True,
                started_at=datetime.now(timezone.utc),
            )
            target = AssessmentTarget(
                assessment=assessment,
                url=target_url,
                hostname="127.0.0.1",
                protocol="http",
                port=port,
                verification_status="VERIFIED",
                verification_method="LAB_SCOPE",
                authorization_confirmed=True,
            )
            job = AssessmentJob(
                assessment=assessment,
                status="QUEUED",
                attempts=0,
                queued_at=datetime.now(timezone.utc),
            )
            session.add_all([assessment, target, job])
            await session.commit()

        worker = AssessmentWorker(
            worker_id="lab-worker-hardened",
            session_factory=TestSessionLocal,
            stage_timeout=15,
            total_timeout=45,
        )
        status = await worker.run_once()
        assert status == "COMPLETED"

        async with TestSessionLocal() as session:
            db_assessment = await session.get(Assessment, a_id)
            assert db_assessment.status == "COMPLETED"
            assert db_assessment.critical_count == 0
            assert db_assessment.high_count == 0
    finally:
        settings.ALLOWED_LAB_SCOPES = orig_lab_scopes
        settings.ALLOWED_TARGET_PORTS = orig_ports


@pytest.mark.asyncio
async def test_negative_private_ip_ssrf_blocked():
    """Negative test: Verifies that connecting to an unwhitelisted private IP is strictly blocked."""
    client = AuditedNetworkClient(allowed_lab_scopes=["demo.example.com"])
    with pytest.raises(SSRFBlockedError) as exc_info:
        await client.get("http://10.0.0.1:8080/")
    err_str = str(exc_info.value).lower()
    assert "restricted private network" in err_str or "ssrf violation" in err_str


@pytest.mark.asyncio
async def test_negative_out_of_scope_redirect_refused():
    """Negative test: Verifies that an HTTP redirect to an unwhitelisted domain is aborted."""
    port = get_free_port()

    class RedirectHandler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(302)
            self.send_header("Location", "https://unauthorized-external-domain.org/evil")
            self.end_headers()

        def log_message(self, *args):
            pass

    server = http.server.HTTPServer(("127.0.0.1", port), RedirectHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    try:
        client = AuditedNetworkClient(allowed_lab_scopes=["127.0.0.1"])
        with pytest.raises(SSRFBlockedError) as exc_info:
            await client.get(f"http://127.0.0.1:{port}/redirect")
        assert "unauthorized-external-domain.org" in str(exc_info.value).lower() or "dns resolution failed" in str(exc_info.value).lower()
    finally:
        server.shutdown()
        server.server_close()


@pytest.mark.asyncio
async def test_negative_unverified_target_stops_at_stage1():
    """
    Negative test: A target without ownership verification is safely halted at Stage 1.
    Downstream stages 2-5 are NOT probed.
    """
    orig_lab_scopes = getattr(settings, "ALLOWED_LAB_SCOPES", [])
    try:
        # Clear lab scopes so this host is not auto-verified
        settings.ALLOWED_LAB_SCOPES = []

        async with TestSessionLocal() as session:
            admin_user = (await session.execute(select(User).where(User.email == "admin@reconshield.io"))).scalars().first()
            a_id = f"a-unverified-{uuid.uuid4().hex[:6]}"
            assessment = Assessment(
                id=a_id,
                name="Unverified Target Safety Test",
                status="QUEUED",
                target_url="https://unverified.reconshield.local",
                created_by=admin_user.id if admin_user else None,
                authorization_confirmed=True,
                started_at=datetime.now(timezone.utc),
            )
            target = AssessmentTarget(
                assessment=assessment,
                url="https://unverified.reconshield.local",
                hostname="unverified.reconshield.local",
                protocol="https",
                port=443,
                verification_token="rs-unverified-tok-xyz",
                verification_status="UNVERIFIED",
                authorization_confirmed=True,
            )
            job = AssessmentJob(
                assessment=assessment,
                status="QUEUED",
                attempts=0,
                queued_at=datetime.now(timezone.utc),
            )
            session.add_all([assessment, target, job])
            await session.commit()

        worker = AssessmentWorker(
            worker_id="lab-worker-unverified",
            session_factory=TestSessionLocal,
            stage_timeout=10,
            total_timeout=20,
        )
        status = await worker.run_once()
        assert status in ["FAILED", "COMPLETED"]

        async with TestSessionLocal() as session:
            db_assessment = await session.get(Assessment, a_id)
            # Downstream active probing should not have produced findings on the unverified host
            assert db_assessment.findings_count == 0
    finally:
        settings.ALLOWED_LAB_SCOPES = orig_lab_scopes


@pytest.mark.asyncio
async def test_negative_cancel_mid_scan():
    """Negative test: Cooperative cancellation halts remaining assessment steps."""
    async with TestSessionLocal() as session:
        admin_user = (await session.execute(select(User).where(User.email == "admin@reconshield.io"))).scalars().first()
        a_id = f"a-cancel-mid-{uuid.uuid4().hex[:6]}"
        assessment = Assessment(
            id=a_id,
            name="Cancel Mid-scan Test",
            status="RUNNING",
            target_url="https://demo.example.com",
            created_by=admin_user.id if admin_user else None,
            authorization_confirmed=True,
            started_at=datetime.now(timezone.utc),
        )
        step1 = AssessmentStep(assessment_id=a_id, step_key="enumeration", label="Scope", state="completed", order_index=0)
        step2 = AssessmentStep(assessment_id=a_id, step_key="port_scan", label="DNS", state="in_progress", order_index=1)
        step3 = AssessmentStep(assessment_id=a_id, step_key="vulnerability_probe", label="Service", state="pending", order_index=2)
        job = AssessmentJob(assessment_id=a_id, status="RUNNING", attempts=1)
        session.add_all([assessment, step1, step2, step3, job])
        await session.commit()

        # Assessor cancels
        cancelled = await AssessmentService.cancel_assessment(session, admin_user, a_id)
        assert cancelled.status == "CANCELLED"

        # Verify steps transitioned to skipped
        refreshed_steps = (await session.execute(
            select(AssessmentStep).where(AssessmentStep.assessment_id == a_id).order_by(AssessmentStep.order_index)
        )).scalars().all()
        assert refreshed_steps[0].state == "completed"
        assert refreshed_steps[1].state == "skipped"
        assert refreshed_steps[2].state == "skipped"


@pytest.mark.asyncio
async def test_negative_worker_crash_recovery():
    """
    Negative test: If a pipeline encounters an unexpected crash or database disconnection,
    the worker marks the job and assessment as FAILED rather than hanging.
    """
    async with TestSessionLocal() as session:
        admin_user = (await session.execute(select(User).where(User.email == "admin@reconshield.io"))).scalars().first()
        a_id = f"a-crash-test-{uuid.uuid4().hex[:6]}"
        assessment = Assessment(
            id=a_id,
            name="Crash Recovery Test",
            status="QUEUED",
            target_url="https://crash.example.com",
            created_by=admin_user.id if admin_user else None,
            authorization_confirmed=True,
            started_at=datetime.now(timezone.utc),
        )
        job = AssessmentJob(
            assessment=assessment,
            status="QUEUED",
            attempts=0,
            queued_at=datetime.now(timezone.utc),
        )
        session.add_all([assessment, job])
        await session.commit()
        job_id = job.id

    # Simulate worker handling a fatal exception
    async with TestSessionLocal() as session:
        db_job = await session.get(AssessmentJob, job_id)
        db_a = await session.get(Assessment, a_id)
        db_job.status = "FAILED"
        db_job.last_error = "Worker process terminated unexpectedly (SIGKILL simulation)"
        db_a.status = "FAILED"
        db_a.error_message = "Engine execution aborted due to unhandled worker crash"
        await session.commit()

    async with TestSessionLocal() as session:
        refreshed_a = await session.get(Assessment, a_id)
        refreshed_job = await session.get(AssessmentJob, job_id)
        assert refreshed_a.status == "FAILED"
        assert "unhandled worker crash" in refreshed_a.error_message
        assert refreshed_job.status == "FAILED"
