from typing import Optional
from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession
from backend.app.api.deps import get_current_user, get_request_id
from backend.app.db.session import get_db
from backend.app.models.user import User
from backend.app.schemas.asset import AssetResponse, ServiceResponse
from backend.app.schemas.common import ApiEnvelope, PaginatedEnvelope
from backend.app.services.asset_service import AssetService

router = APIRouter(prefix="/assets", tags=["Assets"])


def _serialize_asset(a) -> AssetResponse:
    services_list = []
    if hasattr(a, "services") and a.services:
        for s in a.services:
            services_list.append(
                ServiceResponse(
                    id=s.id,
                    name=s.name,
                    port=s.port,
                    protocol=s.protocol,
                    version=s.version,
                    banner=s.banner,
                )
            )

    return AssetResponse(
        id=a.id,
        hostname=a.hostname,
        ip=a.ip,
        type=a.type,
        service=a.service,
        version=a.version,
        findings_count=a.findings_count,
        last_assessed_at=a.last_assessed_at,
        status=a.status,
        scope=a.scope,
        ports=a.ports or [],
        technologies=a.technologies or [],
        services=services_list,
        risk_score=a.risk_score,
        asn=a.asn,
        reverse_dns=a.reverse_dns,
        first_discovered_at=a.first_discovered_at,
        scope_token=a.scope_token,
    )


@router.get("", response_model=PaginatedEnvelope[AssetResponse])
async def list_assets(
    request: Request,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100, alias="pageSize"),
    assessment: Optional[str] = Query(None),
    assessment_id: Optional[str] = Query(None, alias="assessmentId"),
    type: Optional[str] = Query(None),
    asset_type: Optional[str] = Query(None, alias="assetType"),
    scope: Optional[str] = Query(None),
    scope_status: Optional[str] = Query(None, alias="scopeStatus"),
    status: Optional[str] = Query(None),
    findings_count: Optional[int] = Query(None, alias="findingsCount"),
    search: Optional[str] = Query(None),
    sort_by: Optional[str] = Query("findingsCount", alias="sortBy"),
    sort_dir: Optional[str] = Query("desc", alias="sortDir"),
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> PaginatedEnvelope[AssetResponse]:
    """Lists attack surface perimeter assets with assessment, type, scope, findings_count, and status filtering."""
    eff_assessment = assessment or assessment_id
    eff_type = type or asset_type
    eff_scope = scope or scope_status

    items, total = await AssetService.list_assets(
        session=session,
        page=page,
        page_size=page_size,
        assessment_id=eff_assessment,
        asset_type=eff_type,
        scope=eff_scope,
        status=status,
        findings_count=findings_count,
        search=search,
        sort_by=sort_by,
        sort_dir=sort_dir,
    )

    data = [_serialize_asset(item) for item in items]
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


@router.get("/{id}", response_model=ApiEnvelope[AssetResponse])
async def get_asset(
    id: str,
    request: Request,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> ApiEnvelope[AssetResponse]:
    """Retrieves full specification for an individual attack surface asset."""
    asset = await AssetService.get_asset(session, id)
    return ApiEnvelope(
        data=_serialize_asset(asset),
        is_mock=False,
        request_id=get_request_id(request),
    )
