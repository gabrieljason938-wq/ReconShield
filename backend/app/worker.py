import asyncio
import logging
import signal
import sys
import uuid
from datetime import datetime, timedelta, timezone
from typing import List, Optional
from sqlalchemy import or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from backend.app.core.config import settings
from backend.app.db.session import AsyncSessionLocal
from backend.app.models.assessment import Assessment
from backend.app.models.assessment_job import AssessmentJob
from backend.app.services.pipeline_runner import (
    PipelineRunner,
    ensure_assessment_steps,
)

logging.basicConfig(
    level=getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO),
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("reconshield.worker")


class AssessmentWorker:
    """
    Decoupled background worker that polls PostgreSQL for QUEUED assessment jobs using
    SELECT ... FOR UPDATE SKIP LOCKED (with SQLite concurrency fallback for tests).

    Executes the 5-stage pipeline, updates heartbeats, handles timeouts and cancellation,
    and includes a periodic reaper for orphan/stale jobs.
    """

    def __init__(
        self,
        worker_id: Optional[str] = None,
        session_factory: Optional[async_sessionmaker[AsyncSession]] = None,
        poll_interval: float = 1.0,
        stage_timeout: int = 60,
        total_timeout: int = 300,
        heartbeat_interval: float = 5.0,
        stale_job_threshold: float = 60.0,
        max_retries: int = 2,
    ) -> None:
        self.worker_id = worker_id or f"worker-{uuid.uuid4().hex[:8]}"
        self.session_factory = session_factory or AsyncSessionLocal
        self.poll_interval = poll_interval
        self.stage_timeout = stage_timeout
        self.total_timeout = total_timeout
        self.heartbeat_interval = heartbeat_interval
        self.stale_job_threshold = stale_job_threshold
        self.max_retries = max_retries
        self._running = False
        self._runner = PipelineRunner(
            session_factory=self.session_factory,
            stage_timeout_seconds=self.stage_timeout,
            total_timeout_seconds=self.total_timeout,
            heartbeat_interval_seconds=self.heartbeat_interval,
            max_retries=self.max_retries,
        )

    async def claim_next_job(self) -> Optional[uuid.UUID]:
        """
        Attempts to claim a single QUEUED job.
        In PostgreSQL: uses SELECT ... FOR UPDATE SKIP LOCKED.
        In SQLite: uses atomic compare-and-swap update to enforce concurrency safety.
        """
        async with self.session_factory() as session:
            bind = session.bind
            dialect_name = getattr(bind, "dialect", None)
            is_postgres = getattr(dialect_name, "name", "") == "postgresql"

            if is_postgres:
                stmt = (
                    select(AssessmentJob)
                    .where(AssessmentJob.status == "QUEUED")
                    .order_by(AssessmentJob.queued_at.asc())
                    .with_for_update(skip_locked=True)
                    .limit(1)
                )
                result = await session.execute(stmt)
                job = result.scalars().first()
                if not job:
                    return None

                now = datetime.now(timezone.utc)
                job.status = "RUNNING"
                job.claimed_by = self.worker_id
                job.started_at = now
                job.heartbeat_at = now
                job.attempts += 1

                assessment = await session.get(Assessment, job.assessment_id)
                if assessment:
                    assessment.status = "RUNNING"
                    if not assessment.started_at:
                        assessment.started_at = now
                    await ensure_assessment_steps(session, assessment.id)

                await session.commit()
                logger.info(f"Worker '{self.worker_id}' claimed job {job.id} for assessment {job.assessment_id}")
                return job.id

            else:
                # SQLite concurrency fallback: find candidate then execute atomic update
                cand_stmt = (
                    select(AssessmentJob.id)
                    .where(AssessmentJob.status == "QUEUED")
                    .order_by(AssessmentJob.queued_at.asc())
                    .limit(1)
                )
                cand_res = await session.execute(cand_stmt)
                cand_id = cand_res.scalar_one_or_none()
                if not cand_id:
                    return None

                now = datetime.now(timezone.utc)
                update_stmt = (
                    update(AssessmentJob)
                    .where(
                        AssessmentJob.id == cand_id,
                        AssessmentJob.status == "QUEUED",
                    )
                    .values(
                        status="RUNNING",
                        claimed_by=self.worker_id,
                        started_at=now,
                        heartbeat_at=now,
                        attempts=AssessmentJob.attempts + 1,
                    )
                )
                upd_res = await session.execute(update_stmt)
                rowcount = getattr(upd_res, "rowcount", 0)
                if rowcount == 0:
                    # Another worker claimed it first
                    return None

                # Successfully claimed, initialize steps and assessment
                job = await session.get(AssessmentJob, cand_id)
                if job:
                    assessment = await session.get(Assessment, job.assessment_id)
                    if assessment:
                        assessment.status = "RUNNING"
                        if not assessment.started_at:
                            assessment.started_at = now
                        await ensure_assessment_steps(session, assessment.id)

                await session.commit()
                logger.info(f"Worker '{self.worker_id}' claimed job {cand_id} (SQLite fallback)")
                return cand_id

    async def reap_stale_jobs(self) -> List[uuid.UUID]:
        """
        Detects orphaned jobs whose workers died or stopped sending heartbeats.
        Requeues jobs under the max retries limit; permanently fails jobs exceeding it.
        """
        async with self.session_factory() as session:
            cutoff = datetime.now(timezone.utc) - timedelta(seconds=self.stale_job_threshold)
            stmt = select(AssessmentJob).where(
                AssessmentJob.status == "RUNNING",
                or_(
                    AssessmentJob.heartbeat_at.is_(None),
                    AssessmentJob.heartbeat_at < cutoff,
                ),
            )
            result = await session.execute(stmt)
            stale_jobs = list(result.scalars().all())

            reaped_ids: List[uuid.UUID] = []
            now = datetime.now(timezone.utc)

            for job in stale_jobs:
                reaped_ids.append(job.id)
                assessment = await session.get(Assessment, job.assessment_id)

                if job.attempts < self.max_retries:
                    logger.warning(
                        f"Reaping stale job {job.id} (last heartbeat: {job.heartbeat_at}). "
                        f"Requeueing (attempt {job.attempts}/{self.max_retries})."
                    )
                    job.status = "QUEUED"
                    job.claimed_by = None
                    job.error_message = f"Worker heartbeat expired (last: {job.heartbeat_at}). Requeued by reaper."
                    if assessment and assessment.status == "RUNNING":
                        assessment.status = "QUEUED"
                else:
                    logger.error(
                        f"Reaping stale job {job.id} (attempts {job.attempts} >= {self.max_retries}). "
                        f"Failing job permanently."
                    )
                    job.status = "FAILED"
                    job.finished_at = now
                    job.error_message = (
                        f"Worker heartbeat expired and max retries exceeded ({job.attempts}/{self.max_retries})."
                    )
                    if assessment and assessment.status == "RUNNING":
                        assessment.status = "FAILED"
                        assessment.completed_at = now
                        assessment.error_message = job.error_message

                        steps = await ensure_assessment_steps(session, assessment.id)
                        for s in steps:
                            if s.state == "in_progress":
                                s.state = "failed"
                                s.finished_at = now
                                s.message = "Failed: worker died unexpectedly"
                            elif s.state == "pending":
                                s.state = "skipped"
                                s.finished_at = now
                                s.message = "Skipped: worker crash reaper cleanup"

            if stale_jobs:
                await session.commit()

            return reaped_ids

    async def run_once(self) -> Optional[str]:
        """Runs a single iteration of reaping stale jobs and executing one claimed job."""
        await self.reap_stale_jobs()
        job_id = await self.claim_next_job()
        if not job_id:
            return None

        status = await self._runner.run(job_id)
        return status

    def _touch_heartbeat_file(self) -> None:
        """Writes current timestamp to /tmp/worker.heartbeat for container health checking."""
        try:
            with open("/tmp/worker.heartbeat", "w") as f:  # nosec B108 - container tmpfs heartbeat file
                f.write(str(datetime.now(timezone.utc).timestamp()))
        except Exception:  # nosec B110
            pass

    async def run_forever(self) -> None:
        """Continuous polling loop for daemon execution."""
        self._running = True
        logger.info(f"Assessment worker '{self.worker_id}' started. Polling for jobs...")
        self._touch_heartbeat_file()

        reap_interval = max(5.0, self.stale_job_threshold / 2)
        last_reap = datetime.now(timezone.utc) - timedelta(seconds=reap_interval)

        while self._running:
            self._touch_heartbeat_file()
            try:
                now = datetime.now(timezone.utc)
                if (now - last_reap).total_seconds() >= reap_interval:
                    await self.reap_stale_jobs()
                    last_reap = now

                job_id = await self.claim_next_job()
                if job_id:
                    await self._runner.run(job_id)
                else:
                    await asyncio.sleep(self.poll_interval)
            except asyncio.CancelledError:
                logger.info(f"Worker '{self.worker_id}' received cancellation signal.")
                break
            except Exception as e:
                logger.exception(f"Unexpected error in worker polling loop: {e}")
                await asyncio.sleep(self.poll_interval)

        logger.info(f"Worker '{self.worker_id}' stopped gracefully.")

    def stop(self) -> None:
        """Signals the worker to exit cleanly after finishing the active job."""
        self._running = False


async def run_worker_process() -> None:
    worker = AssessmentWorker()

    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, worker.stop)
        except NotImplementedError:
            # Signal handling on Windows
            pass

    try:
        await worker.run_forever()
    except (KeyboardInterrupt, SystemExit):
        worker.stop()


if __name__ == "__main__":
    try:
        asyncio.run(run_worker_process())
    except KeyboardInterrupt:
        sys.exit(0)
