from typing import Optional
from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession
from backend.app.api.deps import (
    get_client_ip,
    get_request_id,
    get_user_agent,
    require_roles,
)
from backend.app.db.session import get_db
from backend.app.models.user import User
from backend.app.schemas.common import ApiEnvelope, PaginatedEnvelope
from backend.app.schemas.user import (
    UpdateUserRoleRequest,
    UpdateUserStatusRequest,
    UserResponse,
)
from backend.app.services.user_service import UserService

router = APIRouter(prefix="/users", tags=["Users"])


@router.get("", response_model=PaginatedEnvelope[UserResponse])
async def list_users(
    request: Request,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100, alias="pageSize"),
    role: Optional[str] = Query(None),
    is_active: Optional[bool] = Query(None, alias="isActive"),
    search: Optional[str] = Query(None),
    current_admin: User = Depends(require_roles("ADMIN")),
    session: AsyncSession = Depends(get_db),
) -> PaginatedEnvelope[UserResponse]:
    """
    Lists tenant users with optional filtering by role, active status, and search query.
    Admin-only privileged endpoint.
    """
    ip_address = get_client_ip(request)
    user_agent = get_user_agent(request)

    users, total = await UserService.list_users(
        session=session,
        admin_user=current_admin,
        page=page,
        page_size=page_size,
        role=role,
        is_active=is_active,
        search=search,
        ip_address=ip_address,
        user_agent=user_agent,
    )

    data = [UserResponse.model_validate(u) for u in users]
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


@router.get("/{id}", response_model=ApiEnvelope[UserResponse])
async def get_user(
    id: str,
    request: Request,
    current_admin: User = Depends(require_roles("ADMIN")),
    session: AsyncSession = Depends(get_db),
) -> ApiEnvelope[UserResponse]:
    """
    Retrieves full user profile by ID.
    Admin-only privileged endpoint.
    """
    ip_address = get_client_ip(request)
    user_agent = get_user_agent(request)

    user = await UserService.get_user(
        session=session,
        admin_user=current_admin,
        user_id=id,
        ip_address=ip_address,
        user_agent=user_agent,
    )

    return ApiEnvelope(
        data=UserResponse.model_validate(user),
        is_mock=False,
        request_id=get_request_id(request),
    )


@router.patch("/{id}/role", response_model=ApiEnvelope[UserResponse])
async def update_user_role(
    id: str,
    payload: UpdateUserRoleRequest,
    request: Request,
    current_admin: User = Depends(require_roles("ADMIN")),
    session: AsyncSession = Depends(get_db),
) -> ApiEnvelope[UserResponse]:
    """
    Updates the role assigned to a user (ADMIN, ASSESSOR, or VIEWER).
    Prevents demotion of the last remaining active administrator.
    Admin-only privileged endpoint.
    """
    ip_address = get_client_ip(request)
    user_agent = get_user_agent(request)

    updated_user = await UserService.update_role(
        session=session,
        admin_user=current_admin,
        user_id=id,
        new_role_name=payload.role,
        ip_address=ip_address,
        user_agent=user_agent,
    )

    return ApiEnvelope(
        data=UserResponse.model_validate(updated_user),
        is_mock=False,
        request_id=get_request_id(request),
    )


@router.patch("/{id}/status", response_model=ApiEnvelope[UserResponse])
async def update_user_status(
    id: str,
    payload: UpdateUserStatusRequest,
    request: Request,
    current_admin: User = Depends(require_roles("ADMIN")),
    session: AsyncSession = Depends(get_db),
) -> ApiEnvelope[UserResponse]:
    """
    Activates or deactivates a user account.
    Prevents administrators from deactivating themselves or the last remaining active administrator.
    Admin-only privileged endpoint.
    """
    ip_address = get_client_ip(request)
    user_agent = get_user_agent(request)

    updated_user = await UserService.update_status(
        session=session,
        admin_user=current_admin,
        user_id=id,
        is_active=payload.is_active,
        ip_address=ip_address,
        user_agent=user_agent,
    )

    return ApiEnvelope(
        data=UserResponse.model_validate(updated_user),
        is_mock=False,
        request_id=get_request_id(request),
    )
