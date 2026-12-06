from typing import List, Optional
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from backend.app.db.base import coerce_uuid
from backend.app.models.report import Report


class ReportRepository:
    @staticmethod
    async def get_by_id(session: AsyncSession, report_id: str) -> Optional[Report]:
        # Try lookup by primary key UUID
        try:
            stmt = select(Report).where(Report.id == coerce_uuid(report_id))
            result = await session.execute(stmt)
            report = result.scalar_one_or_none()
            if report:
                return report
        except (ValueError, TypeError, AttributeError):
            pass

        # Fallback to report_number
        stmt = select(Report).where(Report.report_number == report_id)
        result = await session.execute(stmt)
        report = result.scalar_one_or_none()
        if report:
            return report

        # Fallback to assessment_id
        return await ReportRepository.get_by_assessment_id(session, report_id)

    @staticmethod
    async def get_by_report_number(session: AsyncSession, report_number: str) -> Optional[Report]:
        stmt = select(Report).where(Report.report_number == report_number)
        result = await session.execute(stmt)
        return result.scalar_one_or_none()

    @staticmethod
    async def get_by_assessment_id(session: AsyncSession, assessment_id: str) -> Optional[Report]:
        try:
            stmt = (
                select(Report)
                .where(Report.assessment_id == coerce_uuid(assessment_id))
                .order_by(Report.created_at.desc())
            )
            result = await session.execute(stmt)
            return result.scalars().first()
        except Exception:
            return None

    @staticmethod
    async def list_reports(session: AsyncSession) -> List[Report]:
        stmt = select(Report).order_by(Report.created_at.desc())
        result = await session.execute(stmt)
        return list(result.scalars().all())

    @staticmethod
    async def create(session: AsyncSession, report: Report) -> Report:
        session.add(report)
        await session.flush()
        return report
