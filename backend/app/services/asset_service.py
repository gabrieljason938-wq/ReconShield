from typing import List, Optional, Tuple
from sqlalchemy.ext.asyncio import AsyncSession
from backend.app.core.exceptions import NotFoundException
from backend.app.models.asset import Asset
from backend.app.repositories.asset_repository import AssetRepository


class AssetService:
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
        return await AssetRepository.list_assets(
            session=session,
            page=page,
            page_size=page_size,
            assessment_id=assessment_id,
            asset_type=asset_type,
            scope=scope,
            status=status,
            findings_count=findings_count,
            search=search,
            sort_by=sort_by,
            sort_dir=sort_dir,
        )

    @staticmethod
    async def get_asset(session: AsyncSession, asset_id: str) -> Asset:
        asset = await AssetRepository.get_by_id(session, asset_id)
        if not asset:
            raise NotFoundException("Asset", asset_id)
        return asset
