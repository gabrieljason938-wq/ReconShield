import asyncio
import os
import uuid
from datetime import datetime, timedelta, timezone
import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from backend.app.db.base import Base
from backend.app.models.assessment import Assessment
from backend.app.models.assessment_job import AssessmentJob
from backend.app.models.assessment_step import AssessmentStep
from backend.app.models.assessment_target import AssessmentTarget
from backend.app.services.pipeline_runner import (
    PipelineRunner,
    ensure_assessment_steps,
)
from backend.app.worker import AssessmentWorker
from backend.tests.conftest import TestSessionLocal


@pytest.mark.asyncio
async def test_claim_concurrency_two_workers_one_job():
    """
    Concurrency test: Two worker instances compete for the same QUEUED assessment job.
    Exactly one worker must claim the job; the other worker must receive None.
    The claimed job transitions to RUNNING with attempts incremented.
    """
    async with TestSessionLocal() as session:
        # Create an assessment and a single QUEUED job
        assessment_id = f"a-{uuid.uuid4().hex[:8]}"
        assessment = Assessment(
            id=assessment_id,
            name="Concurrency Test Assessment",
            status="QUEUED",
            authorization_confirmed=True,
            progress=0,
        )
        job = AssessmentJob(
            assessment=assessment,
            status="QUEUED",
            attempts=0,
            queued_at=datetime.now(timezone.utc),
        )
        session.add(assessment)
        session.add(job)
        await session.commit()
        job_id = job.id

    worker_a = AssessmentWorker(
        worker_id="worker-alpha",
        session_factory=TestSessionLocal,
    )
    worker_b = AssessmentWorker(
        worker_id="worker-beta",
        session_factory=TestSessionLocal,
    )

    # Both workers attempt to claim concurrently
    results = await asyncio.gather(
        worker_a.claim_next_job(),
        worker_b.claim_next_job(),
    )

    claimed_by_a, claimed_by_b = results

    # Exactly one worker claimed the job
    assert (claimed_by_a is not None and claimed_by_b is None) or (
        claimed_by_a is None and claimed_by_b is not None
    )

    winning_job_id = claimed_by_a or claimed_by_b
    assert winning_job_id == job_id

    # Verify database state
    async with TestSessionLocal() as session:
        refreshed_job = await session.get(AssessmentJob, job_id)
        assert refreshed_job is not None
        assert refreshed_job.status == "RUNNING"
        assert refreshed_job.attempts == 1
        assert refreshed_job.claimed_by in ("worker-alpha", "worker-beta")
        assert refreshed_job.started_at is not None
        assert refreshed_job.heartbeat_at is not None

        refreshed_assessment = await session.get(Assessment, assessment_id)
        assert refreshed_assessment is not None
        assert refreshed_assessment.status == "RUNNING"


@pytest.mark.asyncio
async def test_claim_concurrency_two_workers_postgresql():
    """
    PostgreSQL-specific concurrency test: Proves two workers cannot claim the same
    job concurrently under PostgreSQL using SELECT ... FOR UPDATE SKIP LOCKED.
    """
    pg_url = os.getenv("TEST_POSTGRES_URL") or os.getenv("DOCKER_DATABASE_URL")
    if not pg_url or "postgresql" not in pg_url:
        import socket
        import subprocess
        import sys

        pg_host = "localhost"
        can_connect = False
        try:
            with socket.create_connection(("localhost", 5432), timeout=1.0):
                can_connect = True
        except Exception:
            pass

        if not can_connect and sys.platform == "win32":
            try:
                out = subprocess.check_output(["wsl", "hostname", "-I"], text=True, timeout=2)
                candidate = out.split()[0]
                with socket.create_connection((candidate, 5432), timeout=1.0):
                    pg_host = candidate
            except Exception:
                pass

        pg_url = f"postgresql+psycopg://reconshield:reconshield@{pg_host}:5432/reconshield"

    try:
        engine = create_async_engine(pg_url, echo=False, connect_args={"connect_timeout": 2})
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
    except Exception as exc:
        pytest.skip(f"PostgreSQL not reachable at {pg_url}: {exc}")

    pg_session_factory = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)

    try:
        async with pg_session_factory() as session:
            assessment_id = f"pg-{uuid.uuid4().hex[:8]}"
            assessment = Assessment(
                id=assessment_id,
                name="PostgreSQL Concurrency Test",
                status="QUEUED",
                authorization_confirmed=True,
                progress=0,
            )
            job = AssessmentJob(
                assessment=assessment,
                status="QUEUED",
                attempts=0,
                queued_at=datetime.now(timezone.utc),
            )
            session.add(assessment)
            session.add(job)
            await session.commit()
            job_id = job.id

        worker_a = AssessmentWorker(
            worker_id="pg-worker-1",
            session_factory=pg_session_factory,
        )
        worker_b = AssessmentWorker(
            worker_id="pg-worker-2",
            session_factory=pg_session_factory,
        )

        results = await asyncio.gather(
            worker_a.claim_next_job(),
            worker_b.claim_next_job(),
        )

        claimed_by_a, claimed_by_b = results
        # Exactly one worker claimed the job
        assert (claimed_by_a is not None and claimed_by_b is None) or (
            claimed_by_a is None and claimed_by_b is not None
        ), f"Expected exactly one worker to claim job, got a={claimed_by_a}, b={claimed_by_b}"

        winner = claimed_by_a or claimed_by_b
        assert winner == job_id

        async with pg_session_factory() as session:
            refreshed_job = await session.get(AssessmentJob, job_id)
            assert refreshed_job is not None
            assert refreshed_job.status == "RUNNING"
            assert refreshed_job.attempts == 1
            assert refreshed_job.claimed_by in ("pg-worker-1", "pg-worker-2")
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_status_transitions_queued_to_completed():
    """
    Full pipeline run: Tests correct status transitions from QUEUED -> RUNNING -> COMPLETED.
    All 5 steps transition from pending -> in_progress -> completed with honest milestone messages.
    """
    async with TestSessionLocal() as session:
        assessment_id = f"a-{uuid.uuid4().hex[:8]}"
        assessment = Assessment(
            id=assessment_id,
            name="Happy Path Pipeline Assessment",
            status="QUEUED",
            authorization_confirmed=True,
            progress=0,
        )
        target = AssessmentTarget(
            assessment=assessment,
            url="https://demo.example.com",
            hostname="demo.example.com",
            protocol="https",
            port=443,
            authorization_confirmed=True,
        )
        job = AssessmentJob(
            assessment=assessment,
            status="QUEUED",
            attempts=0,
            queued_at=datetime.now(timezone.utc),
        )
        session.add(assessment)
        session.add(target)
        session.add(job)
        await session.commit()
        job_id = job.id

    worker = AssessmentWorker(
        worker_id="worker-happy-path",
        session_factory=TestSessionLocal,
        stage_timeout=10,
        total_timeout=30,
    )

    # Worker executes a single run
    terminal_status = await worker.run_once()
    assert terminal_status == "COMPLETED"

    # Verify DB state
    async with TestSessionLocal() as session:
        refreshed_job = await session.get(AssessmentJob, job_id)
        assert refreshed_job is not None
        assert refreshed_job.status == "COMPLETED"
        assert refreshed_job.finished_at is not None

        refreshed_assessment = await session.get(Assessment, assessment_id)
        assert refreshed_assessment is not None
        assert refreshed_assessment.status == "COMPLETED"
        assert refreshed_assessment.completed_at is not None
        assert refreshed_assessment.progress == 100

        # Verify steps
        steps = await ensure_assessment_steps(session, refreshed_assessment.id)
        assert len(steps) == 5
        for s in steps:
            assert s.state == "completed"
            assert s.started_at is not None
            assert s.finished_at is not None
            assert s.message is not None
            # Zero fake probe sequence claims
            assert "1,842 probe sequences" not in s.message


@pytest.mark.asyncio
async def test_cooperative_cancellation_mid_run():
    """
    Cooperative cancellation test:
    When cancel_requested is set on the job, the runner aborts between stages.
    Unexecuted steps transition cleanly to 'skipped'.
    """
    async with TestSessionLocal() as session:
        assessment_id = f"a-{uuid.uuid4().hex[:8]}"
        assessment = Assessment(
            id=assessment_id,
            name="Cancellation Test Assessment",
            status="QUEUED",
            authorization_confirmed=True,
            progress=0,
        )
        job = AssessmentJob(
            assessment=assessment,
            status="QUEUED",
            attempts=0,
            queued_at=datetime.now(timezone.utc),
        )
        session.add(assessment)
        session.add(job)
        await session.commit()
        job_id = job.id

    # Create a runner where stage 0 requests cancellation on the job
    runner = PipelineRunner(
        session_factory=TestSessionLocal,
        stage_timeout_seconds=5,
        total_timeout_seconds=15,
    )

    original_execute_stage = runner._execute_stage_logic

    async def execute_stage_and_cancel(stage_def, a_id, session):
        await original_execute_stage(stage_def, a_id, session)
        if stage_def["order_index"] == 0:
            # Simulate cancellation requested right after stage 0
            job_obj = await session.get(AssessmentJob, job_id)
            if job_obj:
                job_obj.cancel_requested = True
                await session.flush()

    runner._execute_stage_logic = execute_stage_and_cancel  # type: ignore

    # Claim the job first
    worker = AssessmentWorker(
        worker_id="worker-cancel",
        session_factory=TestSessionLocal,
    )
    claimed = await worker.claim_next_job()
    assert claimed == job_id

    # Run the pipeline with cancellation trigger
    result = await runner.run(job_id)
    assert result == "CANCELLED"

    # Verify database state
    async with TestSessionLocal() as session:
        refreshed_job = await session.get(AssessmentJob, job_id)
        assert refreshed_job is not None
        assert refreshed_job.status == "CANCELLED"
        assert refreshed_job.finished_at is not None

        refreshed_assessment = await session.get(Assessment, assessment_id)
        assert refreshed_assessment is not None
        assert refreshed_assessment.status == "CANCELLED"

        steps = await ensure_assessment_steps(session, refreshed_assessment.id)
        assert len(steps) == 5
        # Step 0 completed before cancellation was detected
        assert steps[0].state == "completed"
        # Remaining steps must be skipped cleanly
        for s in steps[1:]:
            assert s.state == "skipped"
            assert "skipped" in (s.message or "").lower()


@pytest.mark.asyncio
async def test_stage_timeout_handling():
    """
    Timeout test:
    When an individual stage exceeds the configured stage timeout,
    the active step transitions to 'failed', remaining steps transition to 'skipped',
    and the assessment and job transition to 'FAILED'.
    """
    async with TestSessionLocal() as session:
        assessment_id = f"a-{uuid.uuid4().hex[:8]}"
        assessment = Assessment(
            id=assessment_id,
            name="Timeout Test Assessment",
            status="QUEUED",
            authorization_confirmed=True,
            progress=0,
        )
        job = AssessmentJob(
            assessment=assessment,
            status="QUEUED",
            attempts=0,
            queued_at=datetime.now(timezone.utc),
        )
        session.add(assessment)
        session.add(job)
        await session.commit()
        job_id = job.id

    # Configure runner with a very short stage timeout (0.1s)
    runner = PipelineRunner(
        session_factory=TestSessionLocal,
        stage_timeout_seconds=0.1,  # 100ms
        total_timeout_seconds=5,
    )

    # Mock stage 1 to take 0.5s (longer than 0.1s timeout)
    async def slow_stage_logic(stage_def, a_id, session):
        if stage_def["order_index"] == 1:
            await asyncio.sleep(0.5)

    runner._execute_stage_logic = slow_stage_logic  # type: ignore

    worker = AssessmentWorker(
        worker_id="worker-timeout",
        session_factory=TestSessionLocal,
    )
    claimed = await worker.claim_next_job()
    assert claimed == job_id

    result = await runner.run(job_id)
    assert result == "FAILED"

    # Verify database state
    async with TestSessionLocal() as session:
        refreshed_job = await session.get(AssessmentJob, job_id)
        assert refreshed_job is not None
        assert refreshed_job.status == "FAILED"
        assert "timed out" in (refreshed_job.error_message or "").lower()

        refreshed_assessment = await session.get(Assessment, assessment_id)
        assert refreshed_assessment is not None
        assert refreshed_assessment.status == "FAILED"

        steps = await ensure_assessment_steps(session, refreshed_assessment.id)
        assert steps[0].state == "completed"
        assert steps[1].state == "failed"
        assert "timed out" in (steps[1].message or "").lower()
        # Remaining steps skipped
        assert steps[2].state == "skipped"
        assert steps[3].state == "skipped"
        assert steps[4].state == "skipped"


@pytest.mark.asyncio
async def test_reaper_requeues_and_fails_crashed_jobs():
    """
    Reaper recovery test:
    Case A: Stale job with attempts < max_retries is requeued (status -> QUEUED).
    Case B: Stale job with attempts >= max_retries is failed (status -> FAILED).
    """
    now = datetime.now(timezone.utc)
    stale_heartbeat = now - timedelta(seconds=120)

    async with TestSessionLocal() as session:
        # Job A: attempts = 1 (max_retries = 2) -> should be requeued
        a_id = f"a-{uuid.uuid4().hex[:8]}"
        assessment_a = Assessment(
            id=a_id,
            name="Stale Assessment Requeue",
            status="RUNNING",
            authorization_confirmed=True,
        )
        job_a = AssessmentJob(
            assessment=assessment_a,
            status="RUNNING",
            attempts=1,
            claimed_by="dead-worker-1",
            queued_at=now - timedelta(minutes=10),
            started_at=now - timedelta(minutes=5),
            heartbeat_at=stale_heartbeat,
        )

        # Job B: attempts = 2 (max_retries = 2) -> should be failed
        b_id = f"a-{uuid.uuid4().hex[:8]}"
        assessment_b = Assessment(
            id=b_id,
            name="Stale Assessment Fail",
            status="RUNNING",
            authorization_confirmed=True,
        )
        job_b = AssessmentJob(
            assessment=assessment_b,
            status="RUNNING",
            attempts=2,
            claimed_by="dead-worker-2",
            queued_at=now - timedelta(minutes=20),
            started_at=now - timedelta(minutes=15),
            heartbeat_at=stale_heartbeat,
        )

        session.add_all([assessment_a, job_a, assessment_b, job_b])
        await session.commit()
        job_a_id = job_a.id
        job_b_id = job_b.id

    worker = AssessmentWorker(
        worker_id="active-reaper",
        session_factory=TestSessionLocal,
        stale_job_threshold=60.0,
        max_retries=2,
    )

    reaped_ids = await worker.reap_stale_jobs()
    assert job_a_id in reaped_ids
    assert job_b_id in reaped_ids

    # Verify outcomes
    async with TestSessionLocal() as session:
        # Job A was requeued
        reaped_job_a = await session.get(AssessmentJob, job_a_id)
        assert reaped_job_a is not None
        assert reaped_job_a.status == "QUEUED"
        assert reaped_job_a.claimed_by is None
        assert "heartbeat expired" in (reaped_job_a.error_message or "").lower()

        reaped_ass_a = await session.get(Assessment, a_id)
        assert reaped_ass_a is not None
        assert reaped_ass_a.status == "QUEUED"

        # Job B was failed permanently
        reaped_job_b = await session.get(AssessmentJob, job_b_id)
        assert reaped_job_b is not None
        assert reaped_job_b.status == "FAILED"
        assert reaped_job_b.finished_at is not None
        assert "max retries exceeded" in (reaped_job_b.error_message or "").lower()

        reaped_ass_b = await session.get(Assessment, b_id)
        assert reaped_ass_b is not None
        assert reaped_ass_b.status == "FAILED"


@pytest.mark.asyncio
async def test_get_assessment_returns_real_persisted_steps(client: AsyncClient, assessor_headers: dict):
    """
    API integration test:
    Verifies GET /api/assessments/{id} returns the 5 stages directly from the
    persisted assessment_steps database table.
    """
    async with TestSessionLocal() as session:
        assessment_id = f"a-{uuid.uuid4().hex[:8]}"
        assessment = Assessment(
            id=assessment_id,
            name="API Steps Integration Assessment",
            status="RUNNING",
            authorization_confirmed=True,
            progress=40,
        )
        target = AssessmentTarget(
            assessment=assessment,
            url="https://demo.example.com",
            hostname="demo.example.com",
            protocol="https",
            port=443,
            authorization_confirmed=True,
        )
        now = datetime.now(timezone.utc)
        # Create steps directly in database
        step0 = AssessmentStep(
            assessment=assessment,
            step_key="enumeration",
            label="Target Enumeration & Subdomains",
            state="completed",
            message="Verified target scope and resolution",
            order_index=0,
            started_at=now - timedelta(seconds=20),
            finished_at=now - timedelta(seconds=15),
            duration_seconds=5,
        )
        step1 = AssessmentStep(
            assessment=assessment,
            step_key="port_scan",
            label="Port & Protocol Fingerprinting",
            state="completed",
            message="Identified service ports 80, 443",
            order_index=1,
            started_at=now - timedelta(seconds=15),
            finished_at=now - timedelta(seconds=10),
            duration_seconds=5,
        )
        step2 = AssessmentStep(
            assessment=assessment,
            step_key="vulnerability_probe",
            label="Active Vulnerability Probing",
            state="in_progress",
            message="Executing security header checks...",
            order_index=2,
            started_at=now - timedelta(seconds=10),
        )
        step3 = AssessmentStep(
            assessment=assessment,
            step_key="threat_analysis",
            label="Threat Posture Analysis",
            state="pending",
            order_index=3,
        )
        step4 = AssessmentStep(
            assessment=assessment,
            step_key="report_generation",
            label="Report Generation",
            state="pending",
            order_index=4,
        )
        session.add_all([assessment, target, step0, step1, step2, step3, step4])
        await session.commit()

    # Query via API
    resp = await client.get(f"/assessments/{assessment_id}", headers=assessor_headers)
    assert resp.status_code == 200
    body = resp.json()["data"]

    assert body["id"] == assessment_id
    assert len(body["steps"]) == 5
    assert body["steps"][0]["key"] == "enumeration"
    assert body["steps"][0]["state"] == "completed"
    assert body["steps"][0]["message"] == "Verified target scope and resolution"

    assert body["steps"][1]["key"] == "port_scan"
    assert body["steps"][1]["state"] == "completed"

    assert body["steps"][2]["key"] == "vulnerability_probe"
    assert body["steps"][2]["state"] == "in_progress"

    assert body["steps"][3]["key"] == "threat_analysis"
    assert body["steps"][3]["state"] == "pending"

    assert body["steps"][4]["key"] == "report_generation"
    assert body["steps"][4]["state"] == "pending"
