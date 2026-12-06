from typing import Any, Dict, List, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from backend.app.models.user import User
from backend.app.repositories.dashboard_repository import DashboardRepository


class DashboardService:
    @staticmethod
    async def get_summary(
        session: AsyncSession, user: Optional[User] = None
    ) -> Dict[str, Any]:
        return await DashboardRepository.get_summary(session, user)

    @staticmethod
    async def get_severity_distribution(
        session: AsyncSession, user: Optional[User] = None
    ) -> Dict[str, int]:
        return await DashboardRepository.get_severity_distribution(session, user)

    @staticmethod
    async def get_recent_assessments(
        session: AsyncSession, user: Optional[User] = None, limit: int = 5
    ) -> List[Dict[str, Any]]:
        return await DashboardRepository.get_recent_assessments(session, user, limit)

    @staticmethod
    async def get_remediation_progress(
        session: AsyncSession, user: Optional[User] = None
    ) -> Dict[str, int]:
        return await DashboardRepository.get_remediation_progress(session, user)

    @staticmethod
    async def get_stats(
        session: AsyncSession, user: Optional[User] = None
    ) -> Dict[str, Any]:
        return await DashboardRepository.get_stats(session, user)
