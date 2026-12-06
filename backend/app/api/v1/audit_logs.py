from typing import Optional
from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession
from backend.app.api.deps import get_request_id, require_role
from backend.app.db.session import get_db
from backend.app.models.user import User
from backend.app.schemas.audit_log import AuditLogResponse
from backend.app.schemas.common import PaginatedEnvelope
from backend.app.services.audit_service import AuditService

router = APIRouter(prefix="/audit-logs", tags=["Audit Logs"])


def _serialize_audit_log(entry) -> AuditLogResponse:
    metadata_val = getattr(entry, "log_metadata", None) or getattr(entry, "details", None)
    return AuditLogResponse(
        id=str(entry.id),
        user_id=str(entry.user_id) if entry.user_id else None,
        user_email=entry.user_email,
        action=entry.action,
        entity_type=entry.entity_type,
        entity_id=entry.entity_id,
        metadata=metadata_val,
        ip_address=entry.ip_address,
        status=entry.status or "success",
        created_at=entry.created_at,
    )


@router.get("", response_model=PaginatedEnvelope[AuditLogResponse])
async def list_audit_logs(
    request: Request,
    page: int = Query(default=1, ge=1, description="Page number"),
    per_page: int = Query(default=20, ge=1, le=100, alias="pageSize", description="Items per page"),
    action: Optional[str] = Query(default=None, description="Filter by event action (e.g. AUTH_LOGIN_SUCCESS)"),
    entity_type: Optional[str] = Query(default=None, alias="resourceType", description="Filter by entity type"),
    user_id: Optional[str] = Query(default=None, alias="userId", description="Filter by user ID"),
    status: Optional[str] = Query(default=None, description="Filter by event outcome status"),
    current_user: User = Depends(require_role(["admin"])),
    session: AsyncSession = Depends(get_db),
) -> PaginatedEnvelope[AuditLogResponse]:
    """
    Administrator-only audit log retrieval endpoint with pagination and multi-parameter filters.
    Provides complete tamper-evident visibility over security-critical system operations.
    """
    items, total = await AuditService.list_audit_logs(
        session=session,
        page=page,
        per_page=per_page,
        action=action,
        entity_type=entity_type,
        user_id=user_id,
        status=status,
    )

    data = [_serialize_audit_log(item) for item in items]
    return PaginatedEnvelope(
        data=data,
        total=total,
        page=page,
        page_size=per_page,
        has_next_page=(page * per_page) < total,
        has_prev_page=page > 1,
        is_mock=False,
        request_id=get_request_id(request),
    )
