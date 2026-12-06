from typing import List, Optional, Tuple
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from backend.app.db.base import coerce_uuid
from backend.app.models.notification import Notification


class NotificationRepository:
    @staticmethod
    async def get_by_id(session: AsyncSession, notification_id: str) -> Optional[Notification]:
        try:
            stmt = select(Notification).where(Notification.id == coerce_uuid(notification_id))
            result = await session.execute(stmt)
            return result.scalar_one_or_none()
        except Exception:
            return None

    @staticmethod
    async def list_notifications(
        session: AsyncSession,
        user_id: Optional[str] = None,
        unread: Optional[bool] = None,
        page: int = 1,
        page_size: int = 20,
    ) -> Tuple[List[Notification], int]:
        query = select(Notification)
        count_query = select(func.count(Notification.id))

        if user_id:
            user_uuid = coerce_uuid(user_id)
            query = query.where(Notification.user_id == user_uuid)
            count_query = count_query.where(Notification.user_id == user_uuid)

        if unread is True:
            query = query.where(Notification.is_read.is_(False))
            count_query = count_query.where(Notification.is_read.is_(False))
        elif unread is False:
            query = query.where(Notification.is_read.is_(True))
            count_query = count_query.where(Notification.is_read.is_(True))

        query = query.order_by(Notification.created_at.desc())

        total_result = await session.execute(count_query)
        total = total_result.scalar_one()

        offset = (page - 1) * page_size
        query = query.offset(offset).limit(page_size)

        result = await session.execute(query)
        items = list(result.scalars().all())
        return items, total

    @staticmethod
    async def mark_as_read(
        session: AsyncSession, notification_id: str, user_id: Optional[str] = None
    ) -> bool:
        stmt = (
            update(Notification)
            .where(Notification.id == coerce_uuid(notification_id))
        )
        if user_id:
            stmt = stmt.where(Notification.user_id == coerce_uuid(user_id))
        stmt = stmt.values(is_read=True)
        result = await session.execute(stmt)
        await session.flush()
        return bool(getattr(result, "rowcount", 0) > 0)

    @staticmethod
    async def mark_all_as_read(session: AsyncSession, user_id: Optional[str] = None) -> int:
        if not user_id:
            return 0
        stmt = (
            update(Notification)
            .where(
                Notification.user_id == coerce_uuid(user_id),
                Notification.is_read.is_(False),
            )
            .values(is_read=True)
        )
        result = await session.execute(stmt)
        await session.flush()
        return int(getattr(result, "rowcount", 0))

    @staticmethod
    async def create(session: AsyncSession, notification: Notification) -> Notification:
        session.add(notification)
        await session.flush()
        return notification
