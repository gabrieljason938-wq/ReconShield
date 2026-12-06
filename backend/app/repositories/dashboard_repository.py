from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from backend.app.db.base import format_uuid
from backend.app.models.assessment import Assessment
from backend.app.models.asset import Asset
from backend.app.models.audit_log import AuditLog
from backend.app.models.finding import Finding
from backend.app.models.user import User


class DashboardRepository:
    @staticmethod
    def _scoped_assessment_ids_subquery(user: Optional[User]):
        """Subquery that returns assessment IDs the user has authorization to view."""
        query = select(Assessment.id)
        if not user:
            return query.where(func.upper(Assessment.status) != "DRAFT")

        role_norm = (user.role or "").lower().strip()
        if role_norm == "admin":
            return query

        if role_norm in ("assessor", "security_assessor") and user.id:
            return query.where(
                or_(
                    Assessment.created_by == str(user.id),
                    Assessment.created_by.is_(None),
                    func.upper(Assessment.status) != "DRAFT",
                )
            )

        # Viewer / stakeholder role sees non-draft assessments
        return query.where(func.upper(Assessment.status) != "DRAFT")

    @classmethod
    async def get_summary(
        cls, session: AsyncSession, user: Optional[User] = None
    ) -> Dict[str, Any]:
        """Calculates dashboard summary metrics from the database with efficient aggregate queries."""
        scoped_ids = cls._scoped_assessment_ids_subquery(user)

        # 1. Total Assessments
        ass_res = await session.execute(
            select(func.count(Assessment.id)).where(Assessment.id.in_(scoped_ids))
        )
        total_assessments = ass_res.scalar_one() or 0

        # 2. Assets Discovered (all assets discovered in authorized perimeter/inventory)
        assets_res = await session.execute(select(func.count(Asset.id)))
        assets_discovered = assets_res.scalar_one() or 0

        # 3. Vulnerabilities Found
        vuln_res = await session.execute(
            select(func.count(Finding.id)).where(Finding.assessment_id.in_(scoped_ids))
        )
        vulnerabilities_found = vuln_res.scalar_one() or 0

        # 4. High-risk Findings (Active CRITICAL & HIGH findings)
        hr_res = await session.execute(
            select(func.count(Finding.id)).where(
                Finding.assessment_id.in_(scoped_ids),
                func.upper(Finding.severity).in_(["CRITICAL", "HIGH"]),
                func.upper(Finding.status).notin_(
                    ["RESOLVED", "REMEDIATED", "FALSE_POSITIVE"]
                ),
            )
        )
        high_risk_findings = hr_res.scalar_one() or 0

        # 5. Security Posture Score (Calculated only if genuinely derivable from stored check results)
        comp_res = await session.execute(
            select(func.count(Assessment.id)).where(
                Assessment.id.in_(scoped_ids),
                func.upper(Assessment.status) == "COMPLETED",
            )
        )
        completed_count = comp_res.scalar_one() or 0

        if completed_count == 0:
            posture_score = None
            posture_score_reason = (
                "Insufficient assessment check results to derive posture score"
            )
        else:
            # Query active findings distribution to compute penalty deductions
            dist_res = await session.execute(
                select(Finding.severity, func.count(Finding.id))
                .where(
                    Finding.assessment_id.in_(scoped_ids),
                    func.upper(Finding.status).notin_(
                        ["RESOLVED", "REMEDIATED", "FALSE_POSITIVE"]
                    ),
                )
                .group_by(Finding.severity)
            )
            dist_map = {sev.upper(): cnt for sev, cnt in dist_res.all()}
            deductions = (
                dist_map.get("CRITICAL", 0) * 15
                + dist_map.get("HIGH", 0) * 8
                + dist_map.get("MEDIUM", 0) * 3
                + dist_map.get("LOW", 0) * 1
            )
            posture_score = max(0, min(100, 100 - deductions))
            posture_score_reason = None

        return {
            "total_assessments": total_assessments,
            "assets_discovered": assets_discovered,
            "vulnerabilities_found": vulnerabilities_found,
            "high_risk_findings": high_risk_findings,
            "posture_score": posture_score,
            "posture_score_reason": posture_score_reason,
        }

    @classmethod
    async def get_severity_distribution(
        cls, session: AsyncSession, user: Optional[User] = None
    ) -> Dict[str, int]:
        """Calculates threat distribution across severities for scoped accessible findings."""
        scoped_ids = cls._scoped_assessment_ids_subquery(user)
        distribution = {
            "critical": 0,
            "high": 0,
            "medium": 0,
            "low": 0,
            "informational": 0,
        }

        stmt = (
            select(Finding.severity, func.count(Finding.id))
            .where(Finding.assessment_id.in_(scoped_ids))
            .group_by(Finding.severity)
        )
        res = await session.execute(stmt)
        for sev, count in res.all():
            k = sev.lower()
            if k == "info":
                k = "informational"
            if k in distribution:
                distribution[k] = count

        return distribution

    @classmethod
    async def get_recent_assessments(
        cls, session: AsyncSession, user: Optional[User] = None, limit: int = 5
    ) -> List[Dict[str, Any]]:
        """Retrieves latest N scoped assessments with target, date, findings count, and highest severity."""
        scoped_ids = cls._scoped_assessment_ids_subquery(user)
        safe_limit = min(max(1, limit), 50)

        stmt = (
            select(Assessment)
            .where(Assessment.id.in_(scoped_ids))
            .options(
                selectinload(Assessment.targets),
                selectinload(Assessment.findings),
            )
            .order_by(
                func.coalesce(Assessment.started_at, Assessment.created_at).desc()
            )
            .limit(safe_limit)
        )
        res = await session.execute(stmt)
        assessments = list(res.scalars().all())

        results = []
        sev_rank = {"CRITICAL": 5, "HIGH": 4, "MEDIUM": 3, "LOW": 2, "INFO": 1}

        for a in assessments:
            target_str = a.targets[0].url if a.targets else a.target_url
            findings = a.findings or []
            findings_count = len(findings)

            highest_sev = None
            if findings:
                ranked = sorted(
                    findings,
                    key=lambda f: sev_rank.get(f.severity.upper(), 0),
                    reverse=True,
                )
                highest_sev = ranked[0].severity.lower()
                if highest_sev == "info":
                    highest_sev = "informational"

            results.append(
                {
                    "id": format_uuid(a.id),
                    "target": target_str,
                    "date": a.started_at or a.created_at,
                    "findings_count": findings_count,
                    "highest_severity": highest_sev,
                    "status": a.status.lower(),
                }
            )

        return results

    @classmethod
    async def get_remediation_progress(
        cls, session: AsyncSession, user: Optional[User] = None
    ) -> Dict[str, int]:
        """Calculates counts of open, resolved, and accepted risk findings across the scoped assessments."""
        scoped_ids = cls._scoped_assessment_ids_subquery(user)

        stmt = (
            select(Finding.status, func.count(Finding.id))
            .where(Finding.assessment_id.in_(scoped_ids))
            .group_by(Finding.status)
        )
        res = await session.execute(stmt)
        status_counts = {stat.upper(): count for stat, count in res.all()}

        open_count = (
            status_counts.get("OPEN", 0)
            + status_counts.get("ACKNOWLEDGED", 0)
            + status_counts.get("IN_PROGRESS", 0)
            + status_counts.get("IN_REVIEW", 0)
        )
        resolved_count = (
            status_counts.get("RESOLVED", 0) + status_counts.get("REMEDIATED", 0)
        )
        accepted_risk_count = (
            status_counts.get("ACCEPTED_RISK", 0) + status_counts.get("ACCEPTED", 0)
        )
        total = open_count + resolved_count + accepted_risk_count

        return {
            "open": open_count,
            "resolved": resolved_count,
            "accepted_risk": accepted_risk_count,
            "total": total,
        }

    @classmethod
    async def get_stats(
        cls, session: AsyncSession, user: Optional[User] = None
    ) -> Dict[str, Any]:
        """Provides the aggregate payload for the legacy/frontend /dashboard/stats route."""
        summary = await cls.get_summary(session, user)
        distribution = await cls.get_severity_distribution(session, user)

        # Active Scans
        scoped_ids = cls._scoped_assessment_ids_subquery(user)
        active_res = await session.execute(
            select(func.count(Assessment.id)).where(
                Assessment.id.in_(scoped_ids),
                func.upper(Assessment.status).in_(["QUEUED", "RUNNING"]),
            )
        )
        active_scans = active_res.scalar_one() or 0

        posture_score = summary["posture_score"] if summary["posture_score"] is not None else 100
        if posture_score >= 85:
            posture_label = "Good"
            posture_rank = "Top 15% in industry"
        elif posture_score >= 65:
            posture_label = "Moderate"
            posture_rank = "Top 35% in industry"
        elif posture_score >= 45:
            posture_label = "Needs Attention"
            posture_rank = "Average in industry"
        else:
            posture_label = "Critical"
            posture_rank = "Bottom 20% in industry"

        # Monthly new items
        now = datetime.now(timezone.utc)
        first_of_month = datetime(now.year, now.month, 1, tzinfo=timezone.utc)

        new_ass_res = await session.execute(
            select(func.count(Assessment.id)).where(
                Assessment.id.in_(scoped_ids), Assessment.created_at >= first_of_month
            )
        )
        new_assessments_this_month = new_ass_res.scalar_one() or 0

        new_ast_res = await session.execute(
            select(func.count(Asset.id)).where(Asset.created_at >= first_of_month)
        )
        new_assets_this_month = new_ast_res.scalar_one() or 0

        # Recent Activity from Audit Logs
        recent_audit_res = await session.execute(
            select(AuditLog).order_by(AuditLog.created_at.desc()).limit(6)
        )
        recent_activity = [
            {
                "id": log.id,
                "type": log.action.lower(),
                "message": f"{log.action.replace('_', ' ').title()}: {log.resource_type} ({log.resource_id or ''})",
                "timestamp": log.timestamp,
            }
            for log in recent_audit_res.scalars().all()
        ]

        return {
            "total_assessments": summary["total_assessments"],
            "assets_discovered": summary["assets_discovered"],
            "findings_count": summary["vulnerabilities_found"],
            "high_risk_findings": summary["high_risk_findings"],
            "security_posture_score": posture_score,
            "posture_label": posture_label,
            "posture_rank": posture_rank,
            "new_assessments_this_month": new_assessments_this_month,
            "new_assets_this_month": new_assets_this_month,
            "active_scans": active_scans,
            "distribution": distribution,
            "recent_activity": recent_activity,
        }
