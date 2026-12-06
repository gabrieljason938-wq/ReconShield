import uuid
from datetime import datetime, timezone
from typing import Optional, Tuple
from sqlalchemy.ext.asyncio import AsyncSession
from backend.app.core.exceptions import (
    ConflictException,
    UnauthorizedException,
    ValidationException,
)
from backend.app.core.security import (
    create_access_token,
    generate_csrf_token,
    hash_password,
    verify_dummy_password,
    verify_password,
)
from backend.app.models.role import Role
from backend.app.models.user import User
from backend.app.repositories.revoked_token_repository import RevokedTokenRepository
from backend.app.repositories.user_repository import UserRepository
from backend.app.schemas.auth import (
    ChangePasswordRequest,
    LoginRequest,
    RegisterRequest,
)
from backend.app.services.audit_service import AuditService


class AuthService:
    @staticmethod
    async def authenticate(
        session: AsyncSession,
        login_data: LoginRequest,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> Tuple[User, str, str]:
        normalized_email = login_data.email.lower().strip()
        user = await UserRepository.get_by_email(session, normalized_email)

        # Constant-time comparison: if user does not exist, run dummy verification
        if not user:
            verify_dummy_password(login_data.password)
            await AuditService.log_event(
                session=None,
                action="AUTH_LOGIN_FAILED",
                resource_type="User",
                user_email=normalized_email,
                details={"reason": "Invalid credentials"},
                ip_address=ip_address,
                user_agent=user_agent,
                status="failure",
            )
            raise UnauthorizedException("Invalid email or password.")

        if not verify_password(login_data.password, user.hashed_password):
            await AuditService.log_event(
                session=None,
                action="AUTH_LOGIN_FAILED",
                resource_type="User",
                user_id=user.id,
                user_email=user.email,
                details={"reason": "Invalid credentials"},
                ip_address=ip_address,
                user_agent=user_agent,
                status="failure",
            )
            raise UnauthorizedException("Invalid email or password.")

        if not user.is_active:
            await AuditService.log_event(
                session=None,
                action="AUTH_LOGIN_DEACTIVATED",
                resource_type="User",
                user_id=user.id,
                user_email=user.email,
                ip_address=ip_address,
                user_agent=user_agent,
                status="denied",
            )
            raise UnauthorizedException("Account is deactivated. Contact your administrator.")

        # Update last login timestamp
        await UserRepository.update_last_login(session, user.id)

        # Generate unique jti for revocation tracking and cryptographically signed JWT
        token_jti = uuid.uuid4().hex
        token = create_access_token(
            subject=str(user.id),
            role=user.role,
            email=user.email,
            name=user.name,
            jti=token_jti,
        )

        # Generate double-submit CSRF token
        csrf_token = generate_csrf_token()

        # Log successful authentication
        await AuditService.log_event(
            session=session,
            action="AUTH_LOGIN_SUCCESS",
            resource_type="User",
            resource_id=user.id,
            user_id=user.id,
            user_email=user.email,
            ip_address=ip_address,
            user_agent=user_agent,
            status="success",
        )

        return user, token, csrf_token

    @staticmethod
    async def register(
        session: AsyncSession,
        register_data: RegisterRequest,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> User:
        normalized_email = register_data.email.lower().strip()
        existing = await UserRepository.get_by_email(session, normalized_email)
        if existing:
            raise ConflictException("A user with this email already exists.")

        # By default, registration strictly assigns VIEWER role
        viewer_role = await UserRepository.get_role_by_name(session, "VIEWER")
        if not viewer_role:
            viewer_role = Role(
                name="VIEWER",
                description="Read-only stakeholder with dashboard metrics and compliance export privileges",
            )
            session.add(viewer_role)
            await session.flush()

        password_hash = hash_password(register_data.password)

        new_user = User(
            full_name=register_data.name.strip(),
            email=normalized_email,
            password_hash=password_hash,
            is_active=True,
            is_verified=True,
            roles=[viewer_role],
        )

        created_user = await UserRepository.create(session, new_user)

        await AuditService.log_event(
            session=session,
            action="AUTH_REGISTER",
            resource_type="User",
            resource_id=created_user.id,
            user_id=created_user.id,
            user_email=created_user.email,
            details={"role": "VIEWER"},
            ip_address=ip_address,
            user_agent=user_agent,
            status="success",
        )

        return created_user

    @staticmethod
    async def logout(
        session: AsyncSession,
        user: User,
        token_jti: Optional[str] = None,
        token_exp: Optional[int] = None,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> None:
        if token_jti:
            expires_at = (
                datetime.fromtimestamp(token_exp, tz=timezone.utc)
                if token_exp
                else datetime.now(timezone.utc)
            )
            await RevokedTokenRepository.add_revoked_token(
                session=session,
                jti=token_jti,
                expires_at=expires_at,
            )

        await AuditService.log_event(
            session=session,
            action="AUTH_LOGOUT",
            resource_type="User",
            resource_id=user.id,
            user_id=user.id,
            user_email=user.email,
            details={"jtiRevoked": bool(token_jti)},
            ip_address=ip_address,
            user_agent=user_agent,
            status="success",
        )

    @staticmethod
    async def change_password(
        session: AsyncSession,
        user: User,
        data: ChangePasswordRequest,
        token_jti: Optional[str] = None,
        token_exp: Optional[int] = None,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> None:
        if not verify_password(data.current_password, user.hashed_password):
            await AuditService.log_event(
                session=session,
                action="AUTH_CHANGE_PASSWORD_FAILED",
                resource_type="User",
                resource_id=user.id,
                user_id=user.id,
                user_email=user.email,
                details={"reason": "Incorrect current password"},
                ip_address=ip_address,
                user_agent=user_agent,
                status="failure",
            )
            raise UnauthorizedException("Current password is incorrect.")

        if data.new_password == data.current_password:
            raise ValidationException("New password cannot be the same as the current password.")

        new_password_hash = hash_password(data.new_password)
        await UserRepository.update_password(session, user.id, new_password_hash)

        # Invalidate current session token so caller must re-authenticate with new credentials
        if token_jti:
            expires_at = (
                datetime.fromtimestamp(token_exp, tz=timezone.utc)
                if token_exp
                else datetime.now(timezone.utc)
            )
            await RevokedTokenRepository.add_revoked_token(
                session=session,
                jti=token_jti,
                expires_at=expires_at,
            )

        await AuditService.log_event(
            session=session,
            action="AUTH_CHANGE_PASSWORD_SUCCESS",
            resource_type="User",
            resource_id=user.id,
            user_id=user.id,
            user_email=user.email,
            ip_address=ip_address,
            user_agent=user_agent,
            status="success",
        )

