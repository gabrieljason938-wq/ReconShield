import pytest
from pydantic import ValidationError
from backend.app.core.exceptions import (
    ConflictException,
    ForbiddenException,
)
from backend.app.models.assessment import Assessment
from backend.app.models.assessment_job import AssessmentJob
from backend.app.models.user import User
from backend.app.schemas.assessment import CreateAssessmentRequest
from backend.app.services.assessment_engine import NotConfiguredEngine, get_assessment_engine
from backend.app.services.assessment_service import AssessmentService
from backend.tests.conftest import TestSessionLocal


@pytest.mark.asyncio
async def test_service_engine_protocol():
    engine = get_assessment_engine()
    assert isinstance(engine, NotConfiguredEngine)

    job = AssessmentJob(
        assessment_id="a-test-01",
        status="QUEUED",
    )
    # Execution must not raise, mutate status, or simulate fake progress
    await engine.run(job)
    assert job.status == "QUEUED"

    await engine.cancel(job)
    assert job.status == "QUEUED"


@pytest.mark.asyncio
async def test_service_create_invalid_profile():
    async with TestSessionLocal() as session:
        admin_user = await session.get(User, "u-002")
        with pytest.raises(ValidationError):
            # pydantic schema or service raises validation error on unrestricted profile
            req = CreateAssessmentRequest(
                target_url="https://demo.example.com",
                profile="aggressive_exploit_mode",  # type: ignore
                authorized=True,
            )
            await AssessmentService.create_assessment(session, admin_user, req)


@pytest.mark.asyncio
async def test_service_create_unauthorized_attestation():
    async with TestSessionLocal() as session:
        admin_user = await session.get(User, "u-002")
        req = CreateAssessmentRequest(
            target_url="https://demo.example.com",
            profile="basic",
            authorized=False,
        )
        with pytest.raises(ForbiddenException) as exc_info:
            await AssessmentService.create_assessment(session, admin_user, req)
        assert "confirmed" in str(exc_info.value) or "attested" in str(exc_info.value)


@pytest.mark.asyncio
async def test_service_start_illegal_transitions():
    async with TestSessionLocal() as session:
        assessor = await session.get(User, "u-001")
        # a-001 is COMPLETED
        with pytest.raises(ConflictException) as exc_info:
            await AssessmentService.start_assessment(session, assessor, "a-001")
        assert "only DRAFT" in str(exc_info.value)


@pytest.mark.asyncio
async def test_service_cancel_illegal_transitions():
    async with TestSessionLocal() as session:
        assessor = await session.get(User, "u-001")
        # a-001 is already COMPLETED
        with pytest.raises(ConflictException) as exc_info:
            await AssessmentService.cancel_assessment(session, assessor, "a-001")
        assert "already" in str(exc_info.value)


@pytest.mark.asyncio
async def test_service_step_progress_unconfigured_engine():
    # In DRAFT or QUEUED state, all 5 stages must remain pending without fake scan messages
    draft_assessment = Assessment(
        id="a-draft",
        name="Draft Assessment",
        status="DRAFT",
    )
    steps = AssessmentService.get_step_progress(draft_assessment)
    assert len(steps) == 5
    assert all(s.state == "pending" for s in steps)
    assert all(s.message is None for s in steps)

    queued_assessment = Assessment(
        id="a-queued",
        name="Queued Assessment",
        status="QUEUED",
    )
    queued_steps = AssessmentService.get_step_progress(queued_assessment)
    assert len(queued_steps) == 5
    assert all(s.state == "pending" for s in queued_steps)
