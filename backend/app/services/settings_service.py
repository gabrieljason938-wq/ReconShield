import uuid
from typing import Optional, Union
from sqlalchemy.ext.asyncio import AsyncSession
from backend.app.models.settings import UserSettings
from backend.app.models.user import User
from backend.app.repositories.settings_repository import SettingsRepository
from backend.app.schemas.settings import UpdateSettingsRequest
from backend.app.services.audit_service import AuditService


class SettingsService:
    @staticmethod
    async def get_settings(session: AsyncSession, user_id: Union[str, uuid.UUID]) -> UserSettings:
        uid_str = str(user_id)
        settings = await SettingsRepository.get_by_user_id(session, uid_str)
        if not settings:
            # Create default settings for user if not yet initialized
            settings = UserSettings(
                id=f"set-{uuid.uuid4().hex[:8]}",
                user_id=uid_str,
                notifications_email=True,
                notifications_browser=True,
                alert_on_critical=True,
                alert_on_high=True,
                default_scan_profile="standard",
                report_format="pdf",
                timezone="UTC",
            )
            settings = await SettingsRepository.create(session, settings)
        return settings

    @staticmethod
    async def update_settings(
        session: AsyncSession,
        user: User,
        data: UpdateSettingsRequest,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> UserSettings:
        settings = await SettingsService.get_settings(session, user.id)

        update_dict = data.model_dump(exclude_unset=True)
        updated = await SettingsRepository.update(session, settings, update_dict)

        await AuditService.log_event(
            session=session,
            action="UPDATE_SETTINGS",
            resource_type="UserSettings",
            resource_id=settings.id,
            user_id=user.id,
            user_email=user.email,
            details=update_dict,
            ip_address=ip_address,
            user_agent=user_agent,
            status="success",
        )

        return updated
