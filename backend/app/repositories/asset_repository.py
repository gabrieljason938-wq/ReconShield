from typing import Any, List, Optional, Tuple
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from backend.app.db.base import coerce_uuid
from backend.app.models.assessment_target import AssessmentTarget
from backend.app.models.asset import Asset
from backend.app.models.finding import Finding
from backend.app.models.service import Service


class AssetRepository:
    @staticmethod
    async def get_by_id(session: AsyncSession, asset_id: str) -> Optional[Asset]:
        coerced = coerce_uuid(asset_id)
        stmt = (
            select(Asset)
            .where(Asset.id == coerced)
            .options(selectinload(Asset.services), selectinload(Asset.findings))
        )
        result = await session.execute(stmt)
        return result.scalar_one_or_none()

    @staticmethod
    async def list_assets(
        session: AsyncSession,
        page: int = 1,
        page_size: int = 20,
        assessment_id: Optional[str] = None,
        asset_type: Optional[str] = None,
        scope: Optional[str] = None,
        status: Optional[str] = None,
        findings_count: Optional[int] = None,
        search: Optional[str] = None,
        sort_by: Optional[str] = "findingsCount",
        sort_dir: Optional[str] = "desc",
    ) -> Tuple[List[Asset], int]:
        query = select(Asset).options(
            selectinload(Asset.services), selectinload(Asset.findings)
        )
        count_query = select(func.count(Asset.id))

        filters = []

        if assessment_id:
            ass_uuid = coerce_uuid(assessment_id)
            asset_finding_subq = select(Finding.asset_id).where(
                Finding.assessment_id == ass_uuid
            )
            target_subq = select(func.lower(AssessmentTarget.hostname)).where(
                AssessmentTarget.assessment_id == ass_uuid
            )
            filters.append(
                or_(
                    Asset.id.in_(asset_finding_subq),
                    func.lower(Asset.hostname).in_(target_subq),
                )
            )

        if asset_type:
            mapped_type = asset_type.upper()
            if mapped_type in ("IP", "API_ENDPOINT", "URL", "CLOUD_RESOURCE"):
                mapped_type = "HOST"
            filters.append(func.upper(Asset.asset_type) == mapped_type)

        if scope:
            norm_scope = scope.lower().strip()
            if norm_scope in ("in_scope", "true", "1"):
                filters.append(Asset.is_in_scope.is_(True))
            elif norm_scope in ("requires_authorization", "out_of_scope", "false", "0"):
                filters.append(Asset.is_in_scope.is_(False))

        if findings_count is not None and findings_count > 0:
            fc_subq = (
                select(Finding.asset_id)
                .group_by(Finding.asset_id)
                .having(func.count(Finding.id) >= findings_count)
            )
            filters.append(Asset.id.in_(fc_subq))

        if search:
            search_term = f"%{search.strip()}%"
            service_search_subq = select(Service.asset_id).where(
                Service.name.ilike(search_term)
            )
            filters.append(
                or_(
                    Asset.hostname.ilike(search_term),
                    Asset.ip_address.ilike(search_term),
                    Asset.id.in_(service_search_subq),
                )
            )

        if filters:
            query = query.where(*filters)
            count_query = count_query.where(*filters)

        # Sorting
        col: Any
        if sort_by == "findingsCount":
            cnt_expr = (
                select(func.count(Finding.id))
                .where(Finding.asset_id == Asset.id)
                .correlate(Asset)
                .scalar_subquery()
            )
            col = cnt_expr
        elif sort_by == "hostname":
            col = Asset.hostname
        elif sort_by in ("riskScore", "risk_score"):
            col = Asset.risk_score
        else:
            col = Asset.created_at

        if sort_dir == "asc":
            query = query.order_by(col.asc().nulls_last(), Asset.hostname.asc())
        else:
            query = query.order_by(col.desc().nulls_last(), Asset.hostname.asc())

        total_result = await session.execute(count_query)
        total = total_result.scalar_one()

        if total == 0:
            return [], 0

        offset = (page - 1) * page_size
        query = query.offset(offset).limit(page_size)

        result = await session.execute(query)
        items = list(result.scalars().all())
        return items, total

    @staticmethod
    async def create(session: AsyncSession, asset: Asset) -> Asset:
        session.add(asset)
        await session.flush()
        return asset
