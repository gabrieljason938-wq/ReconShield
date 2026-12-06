"""Admin endpoints for system management, emergency controls, and engine kill switch."""

from datetime import datetime, timezone
from typing import Optional
from fastapi import APIRouter, Depends, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.api.deps import (
    get_client_ip,
    get_current_user,
    get_request_id,
    get_user_agent,
    require_roles,
)
from backend.app.core.config import settings
from backend.app.db.session import get_db
from backend.app.models.assessment import Assessment
from backend.app.models.assessment_job import AssessmentJob
from backend.app.models.assessment_step import AssessmentStep
from backend.app.models.user import User
from backend.app.schemas.common import ApiEnvelope
from backend.app.services.audit_service import AuditService

router = APIRouter(prefix="/admin", tags=["Admin"])


class KillSwitchRequest(BaseModel):
    enabled: bool = Field(..., description="Set true to activate emergency kill switch, false to deactivate")
    reason: Optional[str] = Field(default="Emergency administrative control", description="Explanation for audit log")


class KillSwitchResponse(BaseModel):
    kill_switch_active: bool
    aborted_jobs_count: int = 0
    reason: Optional[str] = None
    timestamp: datetime


@router.get(
    "/kill-switch",
    response_model=ApiEnvelope[KillSwitchResponse],
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(require_roles(["ADMIN"]))],
)
async def get_kill_switch_status(
    request: Request,
    current_user: User = Depends(get_current_user),
) -> ApiEnvelope[KillSwitchResponse]:
    """Retrieves current operational status of the global emergency kill switch."""
    return ApiEnvelope(
        data=KillSwitchResponse(
            kill_switch_active=getattr(settings, "ENGINE_KILL_SWITCH", False),
            aborted_jobs_count=0,
            reason=None,
            timestamp=datetime.now(timezone.utc),
        ),
        is_mock=False,
        request_id=get_request_id(request),
    )


@router.post(
    "/kill-switch",
    response_model=ApiEnvelope[KillSwitchResponse],
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(require_roles(["ADMIN"]))],
)
async def toggle_kill_switch(
    payload: KillSwitchRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> ApiEnvelope[KillSwitchResponse]:
    """
    Activates or deactivates the emergency kill switch.
    When activated:
    - Sets ENGINE_KILL_SWITCH = True
    - Immediately aborts all currently RUNNING and QUEUED jobs
    - Rejects any new assessment creation or dispatch
    - Writes an immutable audit log record
    """
    now = datetime.now(timezone.utc)
    settings.ENGINE_KILL_SWITCH = payload.enabled
    aborted_count = 0

    if payload.enabled:
        # Abort all in-flight jobs
        jobs_stmt = select(AssessmentJob).where(
            AssessmentJob.status.in_(["RUNNING", "QUEUED"])
        )
        jobs = (await session.execute(jobs_stmt)).scalars().all()
        for job in jobs:
            job.status = "CANCELLED"
            job.cancel_requested = True
            job.finished_at = now
            job.error_message = f"Aborted by emergency kill switch: {payload.reason}"
            aborted_count += 1

        # Abort all in-flight assessments
        assessments_stmt = select(Assessment).where(
            Assessment.status.in_(["RUNNING", "QUEUED"])
        )
        assessments = (await session.execute(assessments_stmt)).scalars().all()
        for a in assessments:
            a.status = "CANCELLED"
            a.completed_at = now
            a.error_message = f"Aborted by emergency kill switch: {payload.reason}"

        # Mark in-flight / pending steps as skipped
        steps_stmt = select(AssessmentStep).where(
            AssessmentStep.state.in_(["in_progress", "pending"])
        )
        steps = (await session.execute(steps_stmt)).scalars().all()
        for step in steps:
            step.state = "skipped"
            step.finished_at = now
            step.message = "Stage aborted by emergency kill switch"

        await session.commit()

    # Log immutable audit event
    action = "KILL_SWITCH_ACTIVATED" if payload.enabled else "KILL_SWITCH_DEACTIVATED"
    await AuditService.log_event(
        session=session,
        action=action,
        resource_type="System",
        resource_id="ENGINE_KILL_SWITCH",
        user_id=current_user.id,
        user_email=current_user.email,
        details={
            "enabled": payload.enabled,
            "reason": payload.reason,
            "aborted_jobs_count": aborted_count,
        },
        ip_address=get_client_ip(request),
        user_agent=get_user_agent(request),
        status="success",
    )

    return ApiEnvelope(
        data=KillSwitchResponse(
            kill_switch_active=settings.ENGINE_KILL_SWITCH,
            aborted_jobs_count=aborted_count,
            reason=payload.reason,
            timestamp=now,
        ),
        is_mock=False,
        request_id=get_request_id(request),
    )
