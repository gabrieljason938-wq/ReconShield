from typing import List, Optional
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from backend.app.models.assessment_scope import AssessmentScope as AuthorizedScope


class ScopeRepository:
    @staticmethod
    async def get_by_domain(session: AsyncSession, domain: str) -> Optional[AuthorizedScope]:
        stmt = select(AuthorizedScope).where(AuthorizedScope.pattern == domain.lower().strip())
        result = await session.execute(stmt)
        return result.scalar_one_or_none()

    @staticmethod
    async def list_verified_scopes(session: AsyncSession) -> List[AuthorizedScope]:
        stmt = select(AuthorizedScope).where(
            AuthorizedScope.verification_status.in_(["VERIFIED", "verified"])
        )
        result = await session.execute(stmt)
        return list(result.scalars().all())

    @staticmethod
    async def create(session: AsyncSession, scope: AuthorizedScope) -> AuthorizedScope:
        session.add(scope)
        await session.flush()
        return scope
