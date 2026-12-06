from datetime import datetime
from typing import Any, Dict, List, Optional, cast
from fastapi import APIRouter, BackgroundTasks, Depends, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.api.deps import (
    get_client_ip,
    get_current_user,
    get_request_id,
    get_user_agent,
    require_roles,
)
from backend.app.core.config import settings
from backend.app.core.rate_limit import RateLimit
from backend.app.db.base import format_uuid
from backend.app.db.session import get_db
from backend.app.models.assessment import Assessment
from backend.app.models.user import User
from backend.app.schemas.assessment import (
    AssessmentResponse,
    AssessmentStepResponse,
    CreateAssessmentRequest,
)
from backend.app.schemas.common import ApiEnvelope, PaginatedEnvelope
from backend.app.services.assessment_service import AssessmentService
from backend.app.services.pipeline_runner import CANONICAL_STAGES

router = APIRouter(prefix="/assessments", tags=["Assessments"])


def _serialize_assessment(a: Assessment) -> AssessmentResponse:
    step_models = AssessmentService.get_step_progress(a)
    steps = [
        AssessmentStepResponse(
            key=s.key,
            label=s.label,
            state=cast(Any, s.state),
            message=s.message,
            started_at=s.started_at,
            completed_at=s.completed_at,
            duration_seconds=s.duration_seconds,
        )
        for s in step_models
    ]
    return AssessmentResponse(
        id=format_uuid(a.id),
        report_id=a.report_id,
        target_url=a.target_url,
        profile=cast(Any, a.profile),
        status=cast(Any, a.status),
        started_at=a.started_at,
        finished_at=a.finished_at,
        progress=a.progress,
        steps=steps,
        highest_severity=cast(Any, a.highest_severity),
        findings_count=a.findings_count,
        critical_count=a.critical_count,
        high_count=a.high_count,
        medium_count=a.medium_count,
        low_count=a.low_count,
        informational_count=a.informational_count,
        assets_discovered=a.assets_discovered,
        initiated_by=a.initiated_by,
        notes=getattr(a, "notes", None),
        error_message=a.error_message,
    )


@router.get("", response_model=PaginatedEnvelope[AssessmentResponse])
async def list_assessments(
    request: Request,
    page: int = Query(1, ge=1, description="1-indexed page number"),
    page_size: int = Query(20, ge=1, le=100, alias="pageSize", description="Page size bounded to 100"),
    status: Optional[str] = Query(None, description="Optional status filter"),
    sort_by: Optional[str] = Query("startedAt", alias="sortBy", description="Sorting field"),
    sort_dir: Optional[str] = Query("desc", alias="sortDir", description="Sort direction (asc/desc)"),
    search: Optional[str] = Query(None, description="Search term for name or target URL"),
    start_date: Optional[datetime] = Query(None, alias="startDate", description="Start date filter"),
    end_date: Optional[datetime] = Query(None, alias="endDate", description="End date filter"),
    from_date: Optional[datetime] = Query(None, alias="fromDate", description="Alternative start date filter"),
    to_date: Optional[datetime] = Query(None, alias="toDate", description="Alternative end date filter"),
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> PaginatedEnvelope[AssessmentResponse]:
    """
    Lists assessments with pagination, status filtering, date range filter, search,
    and server-side role/ownership access control.
    """
    effective_start = start_date or from_date
    effective_end = end_date or to_date

    items, total = await AssessmentService.list_assessments(
        session=session,
        user=current_user,
        page=page,
        page_size=page_size,
        status=status,
        sort_by=sort_by,
        sort_dir=sort_dir,
        search=search,
        start_date=effective_start,
        end_date=effective_end,
    )

    data = [_serialize_assessment(item) for item in items]
    return PaginatedEnvelope(
        data=data,
        total=total,
        page=page,
        page_size=page_size,
        has_next_page=(page * page_size) < total,
        has_prev_page=page > 1,
        is_mock=False,
        request_id=get_request_id(request),
    )


@router.get("/stages", response_model=ApiEnvelope[List[Dict[str, Any]]])
async def get_pipeline_stages(
    request: Request,
    current_user: User = Depends(get_current_user),
) -> ApiEnvelope[List[Dict[str, Any]]]:
    """
    Returns the five UI stage keys and metadata:
      1. enumeration -> Target Enumeration & Scope Validation
      2. port_scan -> Permitted Domain & Service Discovery
      3. vulnerability_probe -> Security Checks & Header Inspection
      4. threat_analysis -> Vulnerability Analysis & Correlation
      5. report_generation -> Risk Scoring & Report Compilation
    """
    stages_data = [
        {
            "stage_number": idx + 1,
            "step_key": stage["step_key"],
            "key": stage["step_key"],
            "internal_key": stage["step_key"],
            "ui_stage_name": stage["label"],
            "label": stage["label"],
            "description": stage["honest_message"],
        }
        for idx, stage in enumerate(CANONICAL_STAGES)
    ]
    return ApiEnvelope(
        data=stages_data,
        is_mock=False,
        request_id=get_request_id(request),
    )


@router.get("/{id}", response_model=ApiEnvelope[AssessmentResponse])
async def get_assessment(
    id: str,
    request: Request,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> ApiEnvelope[AssessmentResponse]:
    """Retrieves single assessment by ID with complete real step progression."""
    assessment = await AssessmentService.get_assessment(
        session=session,
        user=current_user,
        assessment_id=id,
    )
    return ApiEnvelope(
        data=_serialize_assessment(assessment),
        is_mock=False,
        request_id=get_request_id(request),
    )


@router.post(
    "",
    response_model=ApiEnvelope[AssessmentResponse],
    status_code=status.HTTP_201_CREATED,
    dependencies=[
        Depends(RateLimit("assessment_create", default_limit=settings.RATE_LIMIT_ASSESSMENT_CREATE_PER_MINUTE)),
        Depends(require_roles("ASSESSOR", "ADMIN")),
    ],
)
async def create_assessment(
    payload: CreateAssessmentRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> ApiEnvelope[AssessmentResponse]:
    """
    Initiates an authorized security assessment after server-side scope and attestation verification.
    Creates target and assessment records in DRAFT state in a single transaction.
    """
    ip_address = get_client_ip(request)
    user_agent = get_user_agent(request)

    assessment = await AssessmentService.create_assessment(
        session=session,
        user=current_user,
        data=payload,
        ip_address=ip_address,
        user_agent=user_agent,
    )

    return ApiEnvelope(
        data=_serialize_assessment(assessment),
        is_mock=False,
        request_id=get_request_id(request),
    )


@router.post(
    "/{id}/start",
    response_model=ApiEnvelope[AssessmentResponse],
    dependencies=[
        Depends(RateLimit("assessment_start", default_limit=settings.RATE_LIMIT_ASSESSMENT_START_PER_MINUTE)),
        Depends(require_roles("ASSESSOR", "ADMIN")),
    ],
)
async def start_assessment(
    id: str,
    request: Request,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> ApiEnvelope[AssessmentResponse]:
    """
    Transitions a DRAFT assessment to QUEUED status, creates an assessment_jobs record,
    writes an audit trail event, and dispatches the job to the AssessmentEngine.
    """
    ip_address = get_client_ip(request)
    user_agent = get_user_agent(request)

    started = await AssessmentService.start_assessment(
        session=session,
        user=current_user,
        assessment_id=id,
        background_tasks=background_tasks,
        ip_address=ip_address,
        user_agent=user_agent,
    )

    return ApiEnvelope(
        data=_serialize_assessment(started),
        is_mock=False,
        request_id=get_request_id(request),
    )


@router.post(
    "/{id}/cancel",
    response_model=ApiEnvelope[AssessmentResponse],
    dependencies=[
        Depends(RateLimit("assessment_cancel", default_limit=10)),
        Depends(require_roles("ASSESSOR", "ADMIN")),
    ],
)
async def cancel_assessment(
    id: str,
    request: Request,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> ApiEnvelope[AssessmentResponse]:
    """Cancels an active or queued assessment with server-side ownership verification."""
    ip_address = get_client_ip(request)
    user_agent = get_user_agent(request)

    cancelled = await AssessmentService.cancel_assessment(
        session=session,
        user=current_user,
        assessment_id=id,
        ip_address=ip_address,
        user_agent=user_agent,
    )

    return ApiEnvelope(
        data=_serialize_assessment(cancelled),
        is_mock=False,
        request_id=get_request_id(request),
    )
