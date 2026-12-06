from datetime import datetime, timezone
from typing import List, Optional, Tuple
from sqlalchemy import String, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from backend.app.models.assessment import Assessment
from backend.app.models.assessment_target import AssessmentTarget


class AssessmentRepository:
    @staticmethod
    async def get_by_id(session: AsyncSession, assessment_id: str) -> Optional[Assessment]:
        stmt = (
            select(Assessment)
            .options(
                selectinload(Assessment.targets),
                selectinload(Assessment.jobs),
                selectinload(Assessment.findings),
                selectinload(Assessment.reports),
                selectinload(Assessment.creator),
            )
            .where(Assessment.id == assessment_id)
        )
        result = await session.execute(stmt)
        return result.scalar_one_or_none()

    @staticmethod
    async def get_active_by_target(session: AsyncSession, target_url: str) -> Optional[Assessment]:
        stmt = (
            select(Assessment)
            .where(
                Assessment.targets.any(AssessmentTarget.url == target_url),
                func.upper(Assessment.status).in_(["QUEUED", "RUNNING"]),
            )
        )
        result = await session.execute(stmt)
        return result.scalar_one_or_none()

    @staticmethod
    async def list_assessments(
        session: AsyncSession,
        page: int = 1,
        page_size: int = 20,
        status: Optional[str] = None,
        sort_by: Optional[str] = "startedAt",
        sort_dir: Optional[str] = "desc",
        search: Optional[str] = None,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        user_id: Optional[str] = None,
        user_role: Optional[str] = None,
    ) -> Tuple[List[Assessment], int]:
        # Enforce maximum pagination bounds
        safe_page_size = min(max(1, page_size), 100)
        safe_page = max(1, page)

        query = select(Assessment).options(
            selectinload(Assessment.targets),
            selectinload(Assessment.jobs),
            selectinload(Assessment.findings),
            selectinload(Assessment.reports),
            selectinload(Assessment.creator),
        )
        count_query = select(func.count(Assessment.id))

        filters = []

        # 1. Role-based ownership filtering
        # Admins see all assessments.
        # Assessors see their own assessments (including drafts) plus any non-draft assessments.
        # Viewers see all non-draft assessments (read-only audit perspective).
        role_normalized = (user_role or "").lower().strip()
        if role_normalized != "admin":
            if role_normalized in ("assessor", "security_assessor") and user_id:
                filters.append(
                    or_(
                        Assessment.created_by == str(user_id),
                        Assessment.created_by.is_(None),
                        func.upper(Assessment.status) != "DRAFT",
                    )
                )
            else:
                # Viewers and other roles can only view published non-draft assessments
                filters.append(func.upper(Assessment.status) != "DRAFT")

        # 2. Status filter
        if status:
            filters.append(func.upper(Assessment.status) == status.strip().upper())

        # 3. Search filter across assessment name, target URL, and hostname
        if search and search.strip():
            search_term = f"%{search.strip()}%"
            filters.append(
                or_(
                    Assessment.name.ilike(search_term),
                    func.cast(Assessment.id, String).ilike(search_term),
                    Assessment.targets.any(AssessmentTarget.url.ilike(search_term)),
                    Assessment.targets.any(AssessmentTarget.hostname.ilike(search_term)),
                )
            )

        # 4. Date range filters
        if start_date:
            filters.append(
                or_(
                    Assessment.started_at >= start_date,
                    Assessment.created_at >= start_date,
                )
            )
        if end_date:
            filters.append(
                or_(
                    Assessment.started_at <= end_date,
                    Assessment.created_at <= end_date,
                )
            )

        if filters:
            query = query.where(*filters)
            count_query = count_query.where(*filters)

        # 5. Sorting
        sort_column_map = {
            "startedAt": Assessment.started_at,
            "started_at": Assessment.started_at,
            "createdAt": Assessment.created_at,
            "created_at": Assessment.created_at,
            "status": Assessment.status,
            "name": Assessment.name,
            "id": Assessment.id,
        }
        col = sort_column_map.get(str(sort_by or ""), Assessment.started_at)
        if sort_dir and sort_dir.lower() == "asc":
            query = query.order_by(col.asc().nulls_last(), Assessment.id.asc())
        else:
            query = query.order_by(col.desc().nulls_last(), Assessment.id.desc())

        # 6. Total count execution
        total_result = await session.execute(count_query)
        total = total_result.scalar_one()

        # 7. Pagination offset and limit
        offset = (safe_page - 1) * safe_page_size
        query = query.offset(offset).limit(safe_page_size)

        result = await session.execute(query)
        items = list(result.scalars().all())
        return items, total

    @staticmethod
    async def create(session: AsyncSession, assessment: Assessment) -> Assessment:
        session.add(assessment)
        await session.flush()
        return assessment

    @staticmethod
    async def cancel(session: AsyncSession, assessment: Assessment) -> Assessment:
        assessment.status = "CANCELLED"
        assessment.completed_at = datetime.now(timezone.utc)
        await session.flush()
        return assessment
