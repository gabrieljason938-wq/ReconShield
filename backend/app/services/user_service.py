from typing import List, Optional, Tuple
from sqlalchemy.ext.asyncio import AsyncSession
from backend.app.core.exceptions import ForbiddenException, NotFoundException
from backend.app.models.user import User
from backend.app.repositories.user_repository import UserRepository
from backend.app.services.audit_service import AuditService


class UserService:
    @staticmethod
    async def list_users(
        session: AsyncSession,
        admin_user: User,
        page: int = 1,
        page_size: int = 20,
        role: Optional[str] = None,
        is_active: Optional[bool] = None,
        search: Optional[str] = None,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> Tuple[List[User], int]:
        if admin_user.role != "admin":
            raise ForbiddenException("User directory access requires ADMIN role.")

        users, total = await UserRepository.list_users(
            session=session,
            page=page,
            page_size=page_size,
            role=role,
            is_active=is_active,
            search=search,
        )

        await AuditService.log_event(
            session=session,
            action="USER_LIST",
            resource_type="User",
            user_id=admin_user.id,
            user_email=admin_user.email,
            details={"page": page, "pageSize": page_size, "total": total},
            ip_address=ip_address,
            user_agent=user_agent,
            status="success",
        )

        return users, total

    @staticmethod
    async def get_user(
        session: AsyncSession,
        admin_user: User,
        user_id: str,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> User:
        if admin_user.role != "admin":
            raise ForbiddenException("User profile inspection requires ADMIN role.")

        user = await UserRepository.get_by_id(session, user_id)
        if not user:
            raise NotFoundException("User", user_id)

        await AuditService.log_event(
            session=session,
            action="USER_GET",
            resource_type="User",
            resource_id=user.id,
            user_id=admin_user.id,
            user_email=admin_user.email,
            ip_address=ip_address,
            user_agent=user_agent,
            status="success",
        )

        return user

    @staticmethod
    async def update_role(
        session: AsyncSession,
        admin_user: User,
        user_id: str,
        new_role_name: str,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> User:
        if admin_user.role != "admin":
            raise ForbiddenException("Role assignment requires ADMIN role.")

        target_user = await UserRepository.get_by_id(session, user_id)
        if not target_user:
            raise NotFoundException("User", user_id)

        norm_role = new_role_name.upper().strip()
        if norm_role in ("SECURITY_ASSESSOR", "SECURITY ASSESSOR"):
            norm_role = "ASSESSOR"

        # Prevent demoting the last active administrator
        previous_role = target_user.role
        if previous_role == "admin" and norm_role != "ADMIN":
            active_admin_count = await UserRepository.count_active_admins(session)
            if active_admin_count <= 1:
                raise ForbiddenException("Cannot demote the last remaining active administrator.")

        role_obj = await UserRepository.get_role_by_name(session, norm_role)
        if not role_obj:
            raise NotFoundException("Role", norm_role)

        updated_user = await UserRepository.update_role(session, target_user, role_obj)

        await AuditService.log_audit(
            session=session,
            action="USER_ROLE_CHANGED",
            entity_type="User",
            entity_id=str(updated_user.id),
            user_id=admin_user.id,
            user_email=admin_user.email,
            metadata={"previousRole": previous_role, "newRole": norm_role},
            ip_address=ip_address,
            user_agent=user_agent,
            status="success",
        )

        return updated_user

    @staticmethod
    async def update_status(
        session: AsyncSession,
        admin_user: User,
        user_id: str,
        is_active: bool,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> User:
        if admin_user.role != "admin":
            raise ForbiddenException("User status modification requires ADMIN role.")

        target_user = await UserRepository.get_by_id(session, user_id)
        if not target_user:
            raise NotFoundException("User", user_id)

        # Self-deactivation safeguard
        if str(admin_user.id) == str(target_user.id) and not is_active:
            raise ForbiddenException("Administrators cannot deactivate their own account.")

        # Last active administrator safeguard
        if target_user.role == "admin" and not is_active:
            active_admin_count = await UserRepository.count_active_admins(session)
            if active_admin_count <= 1:
                raise ForbiddenException("Cannot deactivate the last remaining active administrator.")

        updated_user = await UserRepository.update_status(session, target_user, is_active)

        action_name = "USER_ACTIVATE" if is_active else "USER_DEACTIVATE"
        await AuditService.log_event(
            session=session,
            action=action_name,
            resource_type="User",
            resource_id=updated_user.id,
            user_id=admin_user.id,
            user_email=admin_user.email,
            details={"isActive": is_active},
            ip_address=ip_address,
            user_agent=user_agent,
            status="success",
        )

        return updated_user
