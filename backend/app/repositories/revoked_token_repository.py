from datetime import datetime, timezone
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from backend.app.models.revoked_token import RevokedToken


class RevokedTokenRepository:
    @staticmethod
    async def add_revoked_token(
        session: AsyncSession,
        jti: str,
        expires_at: datetime,
    ) -> RevokedToken:
        """Stores a revoked JWT identifier in the database."""
        revoked = RevokedToken(
            jti=jti,
            expires_at=expires_at,
            created_at=datetime.now(timezone.utc),
        )
        session.add(revoked)
        await session.flush()
        return revoked

    @staticmethod
    async def is_token_revoked(session: AsyncSession, jti: str) -> bool:
        """Checks if a JWT jti identifier is in the revoked tokens registry."""
        stmt = select(RevokedToken.id).where(RevokedToken.jti == jti)
        result = await session.execute(stmt)
        return result.scalar_one_or_none() is not None
