import logging
from typing import Any, Protocol, runtime_checkable
from backend.app.models.assessment_job import AssessmentJob

logger = logging.getLogger("reconshield.engine")


@runtime_checkable
class AssessmentEngine(Protocol):
    """
    Abstract interface for security assessment engines.
    Concrete engines (e.g. PostgresQueueEngine, worker processes)
    must implement run() and cancel().
    """

    async def run(self, job: AssessmentJob) -> Any:
        """Executes or dispatches an assessment job."""
        ...

    async def cancel(self, job: AssessmentJob) -> Any:
        """Cancels an in-flight assessment job."""
        ...


class NotConfiguredEngine:
    """
    Base milestone implementation:
    Leaves the assessment and job in QUEUED status and records that no active
    security assessment engine is currently connected.
    Strictly avoids simulating progress or fabricating fake findings.
    """

    async def run(self, job: AssessmentJob) -> None:
        logger.warning(
            f"AssessmentEngine is not configured. Assessment job '{job.id}' for assessment "
            f"'{job.assessment_id}' remains QUEUED."
        )

    async def cancel(self, job: AssessmentJob) -> None:
        job.cancel_requested = True
        logger.info(
            f"AssessmentEngine cancel requested for job '{job.id}'."
        )


class PostgresQueueEngine(NotConfiguredEngine):
    """
    PostgreSQL-backed job queue engine.
    Leaves the assessment job persisted in QUEUED status in PostgreSQL.
    The decoupled background worker process (backend/app/worker.py) claims the job
    using SELECT ... FOR UPDATE SKIP LOCKED without Celery or Redis.
    """

    async def run(self, job: AssessmentJob) -> None:
        logger.info(
            f"Assessment job '{job.id}' for assessment '{job.assessment_id}' queued for "
            f"decoupled PostgreSQL worker processing."
        )

    async def cancel(self, job: AssessmentJob) -> None:
        job.cancel_requested = True
        logger.info(
            f"Assessment job '{job.id}' flagged for cooperative cancellation."
        )


_default_engine: AssessmentEngine = PostgresQueueEngine()


def get_assessment_engine() -> AssessmentEngine:
    """Retrieves the active assessment engine instance."""
    return _default_engine


def set_assessment_engine(engine: AssessmentEngine) -> None:
    """Configures the assessment engine instance (useful for dependency injection in testing)."""
    global _default_engine
    _default_engine = engine
