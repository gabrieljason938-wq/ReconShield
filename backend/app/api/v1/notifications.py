from typing import Optional
from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession
from backend.app.api.deps import get_current_user, get_request_id
from backend.app.db.session import get_db
from backend.app.models.user import User
from backend.app.schemas.common import ApiEnvelope, PaginatedEnvelope
from backend.app.schemas.notification import NotificationResponse
from backend.app.services.notification_service import NotificationService

router = APIRouter(prefix="/notifications", tags=["Notifications"])


def _serialize_notification(n) -> NotificationResponse:
    return NotificationResponse(
        id=n.id,
        type=n.type,
        title=n.title,
        message=n.message,
        is_read=n.is_read,
        created_at=n.created_at,
        resource_id=n.resource_id,
        resource_type=n.resource_type,
    )


@router.get("", response_model=PaginatedEnvelope[NotificationResponse])
async def list_notifications(
    request: Request,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100, alias="pageSize"),
    unread: Optional[bool] = Query(None, description="Filter unread notifications"),
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> PaginatedEnvelope[NotificationResponse]:
    """Lists notifications for current user with pagination and optional unread filter."""
    items, total = await NotificationService.list_notifications(
        session=session,
        user_id=current_user.id,
        unread=unread,
        page=page,
        page_size=page_size,
    )

    data = [_serialize_notification(item) for item in items]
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


@router.get("/{id}", response_model=ApiEnvelope[NotificationResponse])
async def get_notification(
    id: str,
    request: Request,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> ApiEnvelope[NotificationResponse]:
    """Retrieves a single notification by ID. Users can only access their own notifications."""
    notif = await NotificationService.get_notification(session, id, current_user.id)
    return ApiEnvelope(
        data=_serialize_notification(notif),
        is_mock=False,
        request_id=get_request_id(request),
    )


@router.patch("/{id}/read", response_model=ApiEnvelope[dict])
@router.post("/{id}/read", response_model=ApiEnvelope[dict])
async def mark_read(
    id: str,
    request: Request,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> ApiEnvelope[dict]:
    """Marks a single notification as read. Users can only access their own notifications."""
    await NotificationService.mark_as_read(session, id, current_user.id)
    return ApiEnvelope(
        data={"success": True},
        is_mock=False,
        request_id=get_request_id(request),
    )


@router.post("/read-all", response_model=ApiEnvelope[dict])
async def mark_all_read(
    request: Request,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> ApiEnvelope[dict]:
    """Marks all notifications for current user as read."""
    count = await NotificationService.mark_all_as_read(session, current_user.id)
    return ApiEnvelope(
        data={"success": True, "count": count},
        is_mock=False,
        request_id=get_request_id(request),
    )
