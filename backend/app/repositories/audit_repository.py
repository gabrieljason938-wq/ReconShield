import uuid
from datetime import datetime
from typing import List, Optional, Tuple, Union
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from backend.app.models.audit_log import AuditLog


class AuditRepository:
    @staticmethod
    async def create(session: AsyncSession, log_entry: AuditLog) -> AuditLog:
        session.add(log_entry)
        await session.flush()
        return log_entry

    @staticmethod
    async def list_recent(session: AsyncSession, limit: int = 10) -> List[AuditLog]:
        stmt = select(AuditLog).order_by(AuditLog.created_at.desc()).limit(limit)
        result = await session.execute(stmt)
        return list(result.scalars().all())

    @staticmethod
    async def list_paginated(
        session: AsyncSession,
        page: int = 1,
        per_page: int = 20,
        action: Optional[str] = None,
        entity_type: Optional[str] = None,
        user_id: Optional[Union[str, uuid.UUID]] = None,
        status: Optional[str] = None,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
    ) -> Tuple[List[AuditLog], int]:
        """
        Retrieves paginated, filtered audit logs using parameterized SQLAlchemy queries.
        Returns: (items: List[AuditLog], total_count: int)
        """
        stmt = select(AuditLog)
        count_stmt = select(func.count(AuditLog.id))

        filters = []
        if action:
            filters.append(AuditLog.action == action.strip())
        if entity_type:
            filters.append(AuditLog.entity_type == entity_type.strip())
        if user_id:
            try:
                uid = uuid.UUID(str(user_id)) if not isinstance(user_id, uuid.UUID) else user_id
                filters.append(AuditLog.user_id == uid)
            except ValueError:
                # If non-UUID format passed, compare as string representation
                filters.append(AuditLog.user_id == user_id)
        if start_date:
            filters.append(AuditLog.created_at >= start_date)
        if end_date:
            filters.append(AuditLog.created_at <= end_date)

        if filters:
            stmt = stmt.where(*filters)
            count_stmt = count_stmt.where(*filters)

        # Count total records matching criteria
        count_res = await session.execute(count_stmt)
        total = count_res.scalar_one()

        # Paginate results
        offset = max(0, (page - 1) * per_page)
        stmt = stmt.order_by(AuditLog.created_at.desc()).offset(offset).limit(per_page)

        result = await session.execute(stmt)
        items = list(result.scalars().all())

        # If status filter provided, filter in-memory if stored in json metadata
        if status:
            filtered_items = [
                i for i in items
                if (i.log_metadata and i.log_metadata.get("status") == status)
                or getattr(i, "status", None) == status
            ]
            return filtered_items, len(filtered_items)

        return items, total
