from typing import Any, Dict, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from backend.app.models.settings import UserSettings

_settings_store: Dict[str, UserSettings] = {}


class SettingsRepository:
    @staticmethod
    async def get_by_user_id(session: AsyncSession, user_id: str) -> Optional[UserSettings]:
        return _settings_store.get(str(user_id))

    @staticmethod
    async def create(session: AsyncSession, settings: UserSettings) -> UserSettings:
        _settings_store[str(settings.user_id)] = settings
        return settings

    @staticmethod
    async def update(
        session: AsyncSession, settings: UserSettings, update_data: Dict[str, Any]
    ) -> UserSettings:
        for key, value in update_data.items():
            if value is not None and hasattr(settings, key):
                setattr(settings, key, value)
        _settings_store[str(settings.user_id)] = settings
        return settings
