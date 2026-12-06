from typing import List
from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession
from backend.app.api.deps import get_current_user, get_request_id
from backend.app.db.session import get_db
from backend.app.models.user import User
from backend.app.schemas.common import ApiEnvelope
from backend.app.schemas.dashboard import (
    ActivityItem,
    DashboardStatsResponse,
    DashboardSummaryResponse,
    RecentAssessmentItem,
    RemediationProgressResponse,
    SeverityDistribution,
    SeverityDistributionResponse,
)
from backend.app.services.dashboard_service import DashboardService

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get("/summary", response_model=ApiEnvelope[DashboardSummaryResponse])
async def get_dashboard_summary(
    request: Request,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> ApiEnvelope[DashboardSummaryResponse]:
    """Calculates dashboard summary metrics (total assessments, assets, vulnerabilities, high-risk findings, posture score)."""
    raw_summary = await DashboardService.get_summary(session, current_user)
    data = DashboardSummaryResponse(**raw_summary)
    return ApiEnvelope(
        data=data,
        is_mock=False,
        request_id=get_request_id(request),
    )


@router.get("/severity-distribution", response_model=ApiEnvelope[SeverityDistributionResponse])
async def get_severity_distribution(
    request: Request,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> ApiEnvelope[SeverityDistributionResponse]:
    """Calculates active finding distribution across critical, high, medium, low, and informational severities."""
    dist = await DashboardService.get_severity_distribution(session, current_user)
    data = SeverityDistributionResponse(**dist)
    return ApiEnvelope(
        data=data,
        is_mock=False,
        request_id=get_request_id(request),
    )


@router.get("/recent-assessments", response_model=ApiEnvelope[List[RecentAssessmentItem]])
async def get_recent_assessments(
    request: Request,
    limit: int = Query(5, ge=1, le=50),
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> ApiEnvelope[List[RecentAssessmentItem]]:
    """Retrieves latest N scoped assessments with target URL, date, findings count, highest severity, and status."""
    raw_recent = await DashboardService.get_recent_assessments(
        session, current_user, limit=limit
    )
    items = [RecentAssessmentItem(**item) for item in raw_recent]
    return ApiEnvelope(
        data=items,
        is_mock=False,
        request_id=get_request_id(request),
    )


@router.get("/remediation-progress", response_model=ApiEnvelope[RemediationProgressResponse])
async def get_remediation_progress(
    request: Request,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> ApiEnvelope[RemediationProgressResponse]:
    """Calculates remediation triage progress across open, resolved, and accepted risk states."""
    raw_prog = await DashboardService.get_remediation_progress(session, current_user)
    data = RemediationProgressResponse(**raw_prog)
    return ApiEnvelope(
        data=data,
        is_mock=False,
        request_id=get_request_id(request),
    )


@router.get("/stats", response_model=ApiEnvelope[DashboardStatsResponse])
async def get_dashboard_stats(
    request: Request,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> ApiEnvelope[DashboardStatsResponse]:
    """Computes real-time aggregated security posture metrics, threat distribution, and audit activity."""
    raw_stats = await DashboardService.get_stats(session, current_user)

    distribution = SeverityDistribution(**raw_stats["distribution"])
    recent_activity = [ActivityItem(**item) for item in raw_stats["recent_activity"]]

    stats = DashboardStatsResponse(
        total_assessments=raw_stats["total_assessments"],
        assets_discovered=raw_stats["assets_discovered"],
        findings_count=raw_stats["findings_count"],
        high_risk_findings=raw_stats["high_risk_findings"],
        security_posture_score=raw_stats["security_posture_score"],
        posture_label=raw_stats["posture_label"],
        posture_rank=raw_stats["posture_rank"],
        new_assessments_this_month=raw_stats["new_assessments_this_month"],
        new_assets_this_month=raw_stats["new_assets_this_month"],
        active_scans=raw_stats["active_scans"],
        distribution=distribution,
        recent_activity=recent_activity,
    )

    return ApiEnvelope(
        data=stats,
        is_mock=False,
        request_id=get_request_id(request),
    )
