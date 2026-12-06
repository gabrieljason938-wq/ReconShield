from datetime import datetime, timezone
from typing import Any, List, Optional, Tuple
from sqlalchemy import case, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from backend.app.db.base import coerce_uuid
from backend.app.models.asset import Asset
from backend.app.models.finding import Finding
from backend.app.models.remediation import Remediation
from backend.app.models.vulnerability_reference import VulnerabilityReference


class FindingRepository:
    @staticmethod
    async def get_by_id(session: AsyncSession, finding_id: str) -> Optional[Finding]:
        coerced = coerce_uuid(finding_id)
        stmt = (
            select(Finding)
            .where(Finding.id == coerced)
            .options(
                selectinload(Finding.vulnerability_references),
                selectinload(Finding.remediations),
                selectinload(Finding.asset),
                selectinload(Finding.service),
            )
        )
        result = await session.execute(stmt)
        return result.scalar_one_or_none()

    @staticmethod
    async def list_findings(
        session: AsyncSession,
        page: int = 1,
        page_size: int = 20,
        assessment_id: Optional[str] = None,
        asset_id: Optional[str] = None,
        severity: Optional[str] = None,
        status: Optional[str] = None,
        verification: Optional[str] = None,
        sort_by: Optional[str] = "detectedAt",
        sort_dir: Optional[str] = "desc",
        search: Optional[str] = None,
    ) -> Tuple[List[Finding], int]:
        query = select(Finding).options(
            selectinload(Finding.vulnerability_references),
            selectinload(Finding.remediations),
            selectinload(Finding.asset),
            selectinload(Finding.service),
        )
        count_query = select(func.count(Finding.id))

        filters = []
        if assessment_id:
            filters.append(Finding.assessment_id == coerce_uuid(assessment_id))
        if asset_id:
            filters.append(Finding.asset_id == coerce_uuid(asset_id))
        if severity:
            sev_mapped = (
                "INFO"
                if severity.lower() in ("info", "informational")
                else severity.upper()
            )
            filters.append(Finding.severity == sev_mapped)
        if status:
            stat_upper = status.upper()
            stat_map = {
                "REMEDIATED": "RESOLVED",
                "RESOLVED": "RESOLVED",
                "IN_REVIEW": "IN_PROGRESS",
                "IN_PROGRESS": "IN_PROGRESS",
                "ACCEPTED": "ACCEPTED_RISK",
                "ACCEPTED_RISK": "ACCEPTED_RISK",
                "FALSE_POSITIVE": "FALSE_POSITIVE",
                "OPEN": "OPEN",
                "ACKNOWLEDGED": "ACKNOWLEDGED",
            }
            filters.append(Finding.status == stat_map.get(stat_upper, stat_upper))
        if verification:
            if verification.lower() == "confirmed":
                filters.append(Finding.confidence == "CONFIRMED")
            elif verification.lower() == "unverified":
                filters.append(Finding.confidence != "CONFIRMED")

        if search:
            search_term = f"%{search.strip()}%"
            ref_subq = select(VulnerabilityReference.finding_id).where(
                VulnerabilityReference.cve_id.ilike(search_term)
            )
            asset_subq = select(Asset.id).where(Asset.hostname.ilike(search_term))
            filters.append(
                or_(
                    Finding.title.ilike(search_term),
                    Finding.description.ilike(search_term),
                    Finding.evidence.ilike(search_term),
                    Finding.id.in_(ref_subq),
                    Finding.asset_id.in_(asset_subq),
                )
            )

        if filters:
            query = query.where(*filters)
            count_query = count_query.where(*filters)

        # Sorting: severity, date, risk
        col: Any
        if sort_by == "severity":
            col = case(
                (Finding.severity == "CRITICAL", 5),
                (Finding.severity == "HIGH", 4),
                (Finding.severity == "MEDIUM", 3),
                (Finding.severity == "LOW", 2),
                (Finding.severity == "INFO", 1),
                else_=0,
            )
        elif sort_by in ("risk", "riskScore", "cvss", "cvss_score"):
            col = Finding.cvss_score
        elif sort_by in ("title",):
            col = Finding.title
        elif sort_by in ("status",):
            col = Finding.status
        else:  # detectedAt, date, createdAt
            col = Finding.created_at

        if sort_dir == "asc":
            query = query.order_by(col.asc().nulls_last(), Finding.id.asc())
        else:
            query = query.order_by(col.desc().nulls_last(), Finding.id.desc())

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
    async def update_status(
        session: AsyncSession,
        finding: Finding,
        status: Optional[str] = None,
        notes: Optional[str] = None,
        assigned_to: Optional[str] = None,
        resolved_at: Optional[datetime] = None,
    ) -> Finding:
        if status:
            status_upper = status.upper()
            if status_upper in ("REMEDIATED", "RESOLVED"):
                db_status = "RESOLVED"
            elif status_upper in ("IN_REVIEW", "IN_PROGRESS"):
                db_status = "IN_PROGRESS"
            elif status_upper in ("ACCEPTED", "ACCEPTED_RISK"):
                db_status = "ACCEPTED_RISK"
            else:
                db_status = status_upper
            finding.status = db_status

        finding.updated_at = datetime.now(timezone.utc)

        # Sync Remediation record
        stmt = select(Remediation).where(Remediation.finding_id == finding.id)
        rem_res = await session.execute(stmt)
        remediation = rem_res.scalars().first()

        if not remediation:
            remediation = Remediation(
                finding_id=finding.id,
                resolution_notes=notes,
                assigned_to=coerce_uuid(assigned_to) if assigned_to else None,
                resolved_at=resolved_at,
            )
            session.add(remediation)
        else:
            if notes is not None:
                remediation.resolution_notes = notes
            if assigned_to is not None:
                remediation.assigned_to = coerce_uuid(assigned_to) if assigned_to else None
            if resolved_at is not None:
                remediation.resolved_at = resolved_at
            elif status and status.upper() not in ("REMEDIATED", "RESOLVED"):
                remediation.resolved_at = None

        if notes:
            finding.notes = notes

        await session.flush()
        await session.refresh(finding)
        return finding

    @staticmethod
    async def create(session: AsyncSession, finding: Finding) -> Finding:
        session.add(finding)
        await session.flush()
        return finding
