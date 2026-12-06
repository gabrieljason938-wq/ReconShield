from typing import Optional
from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession
from backend.app.api.deps import get_client_ip, get_current_user, get_request_id, get_user_agent
from backend.app.db.session import get_db
from backend.app.models.user import User
from backend.app.schemas.common import ApiEnvelope, PaginatedEnvelope
from backend.app.schemas.finding import (
    FindingResponse,
    UpdateFindingRequest,
    UpdateFindingStatusRequest,
    VulnerabilityReferenceResponse,
)
from backend.app.services.finding_service import FindingService

router = APIRouter(prefix="/findings", tags=["Findings"])


def _serialize_finding(f) -> FindingResponse:
    vuln_refs = []
    if hasattr(f, "vulnerability_references") and f.vulnerability_references:
        for ref in f.vulnerability_references:
            vuln_refs.append(
                VulnerabilityReferenceResponse(
                    id=ref.id,
                    cve_id=ref.cve_id,
                    affected_versions=ref.affected_versions,
                    reference_url=ref.reference_url,
                )
            )

    return FindingResponse(
        id=f.id,
        assessment_id=f.assessment_id,
        asset_id=f.asset_id,
        title=f.title,
        severity=f.severity,
        status=f.status,
        verification=f.verification,
        confidence=f.confidence,
        endpoint=f.endpoint,
        evidence=f.evidence,
        impact=f.impact,
        recommendation=f.recommendation,
        detection_method=f.detection_method,
        cve=f.cve,
        cvss=f.cvss,
        remediation=f.remediation or [],
        notes=f.notes,
        assigned_to=f.assigned_to,
        resolved_at=f.resolved_at,
        detected_at=f.detected_at,
        updated_at=f.updated_at,
        references=f.references or [],
        vulnerability_references=vuln_refs,
        tags=f.tags or [],
    )


@router.get("", response_model=PaginatedEnvelope[FindingResponse])
async def list_findings(
    request: Request,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100, alias="pageSize"),
    assessment: Optional[str] = Query(None),
    assessment_id: Optional[str] = Query(None, alias="assessmentId"),
    asset: Optional[str] = Query(None),
    asset_id: Optional[str] = Query(None, alias="assetId"),
    severity: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    verification: Optional[str] = Query(None),
    sort_by: Optional[str] = Query("detectedAt", alias="sortBy"),
    sort_dir: Optional[str] = Query("desc", alias="sortDir"),
    search: Optional[str] = Query(None),
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> PaginatedEnvelope[FindingResponse]:
    """Queries findings across assessments with multi-factor triage filters and sorting."""
    eff_assessment = assessment or assessment_id
    eff_asset = asset or asset_id

    items, total = await FindingService.list_findings(
        session=session,
        page=page,
        page_size=page_size,
        assessment_id=eff_assessment,
        asset_id=eff_asset,
        severity=severity,
        status=status,
        verification=verification,
        sort_by=sort_by,
        sort_dir=sort_dir,
        search=search,
    )

    data = [_serialize_finding(item) for item in items]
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


@router.get("/{id}", response_model=ApiEnvelope[FindingResponse])
async def get_finding(
    id: str,
    request: Request,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> ApiEnvelope[FindingResponse]:
    """Retrieves finding details by ID with evidence, impact, recommendation and linked references."""
    finding = await FindingService.get_finding(session, id)
    return ApiEnvelope(
        data=_serialize_finding(finding),
        is_mock=False,
        request_id=get_request_id(request),
    )


@router.patch("/{id}", response_model=ApiEnvelope[FindingResponse])
async def update_finding(
    id: str,
    payload: UpdateFindingRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> ApiEnvelope[FindingResponse]:
    """Updates status, assignment, and remediation notes for a finding under RBAC control."""
    ip_address = get_client_ip(request)
    user_agent = get_user_agent(request)

    updated = await FindingService.update_finding(
        session=session,
        user=current_user,
        finding_id=id,
        data=payload,
        ip_address=ip_address,
        user_agent=user_agent,
    )

    return ApiEnvelope(
        data=_serialize_finding(updated),
        is_mock=False,
        request_id=get_request_id(request),
    )


@router.patch("/{id}/status", response_model=ApiEnvelope[FindingResponse])
async def update_finding_status(
    id: str,
    payload: UpdateFindingStatusRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> ApiEnvelope[FindingResponse]:
    """Updates remediation status and notes for a finding under RBAC control (frontend client route)."""
    ip_address = get_client_ip(request)
    user_agent = get_user_agent(request)

    updated = await FindingService.update_finding(
        session=session,
        user=current_user,
        finding_id=id,
        data=payload,
        ip_address=ip_address,
        user_agent=user_agent,
    )

    return ApiEnvelope(
        data=_serialize_finding(updated),
        is_mock=False,
        request_id=get_request_id(request),
    )
