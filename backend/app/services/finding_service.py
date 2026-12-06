from datetime import datetime, timezone
from typing import List, Optional, Tuple, Union
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from backend.app.core.exceptions import (
    ForbiddenException,
    NotFoundException,
    ValidationException,
)
from backend.app.db.base import coerce_uuid
from backend.app.models.finding import Finding
from backend.app.models.user import User
from backend.app.repositories.finding_repository import FindingRepository
from backend.app.schemas.finding import UpdateFindingRequest, UpdateFindingStatusRequest
from backend.app.services.audit_service import AuditService
from backend.app.services.notification_service import NotificationService

# Valid lifecycle state transitions for cybersecurity findings
VALID_STATUS_TRANSITIONS = {
    "OPEN": {"OPEN", "ACKNOWLEDGED", "IN_PROGRESS", "RESOLVED", "ACCEPTED_RISK", "FALSE_POSITIVE"},
    "ACKNOWLEDGED": {"OPEN", "ACKNOWLEDGED", "IN_PROGRESS", "RESOLVED", "ACCEPTED_RISK", "FALSE_POSITIVE"},
    "IN_PROGRESS": {"OPEN", "ACKNOWLEDGED", "IN_PROGRESS", "RESOLVED", "ACCEPTED_RISK", "FALSE_POSITIVE"},
    "RESOLVED": {"OPEN", "IN_PROGRESS", "RESOLVED", "ACCEPTED_RISK"},
    "ACCEPTED_RISK": {"OPEN", "IN_PROGRESS", "RESOLVED", "ACCEPTED_RISK"},
    "FALSE_POSITIVE": {"OPEN", "IN_PROGRESS", "FALSE_POSITIVE"},
}

STATUS_MAP = {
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


class FindingService:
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
        return await FindingRepository.list_findings(
            session=session,
            page=page,
            page_size=page_size,
            assessment_id=assessment_id,
            asset_id=asset_id,
            severity=severity,
            status=status,
            verification=verification,
            sort_by=sort_by,
            sort_dir=sort_dir,
            search=search,
        )

    @staticmethod
    async def get_finding(session: AsyncSession, finding_id: str) -> Finding:
        finding = await FindingRepository.get_by_id(session, finding_id)
        if not finding:
            raise NotFoundException("Finding", finding_id)
        return finding

    @staticmethod
    async def update_finding(
        session: AsyncSession,
        user: User,
        finding_id: str,
        data: Union[UpdateFindingRequest, UpdateFindingStatusRequest],
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> Finding:
        # Enforce server-side RBAC: only ASSESSOR or ADMIN may update
        user_role = (user.role or "").lower()
        if user_role not in ["admin", "security_assessor", "assessor"]:
            raise ForbiddenException(
                "Updating finding remediation status and assignment requires ASSESSOR or ADMIN role"
            )

        finding = await FindingRepository.get_by_id(session, finding_id)
        if not finding:
            raise NotFoundException("Finding", finding_id)

        current_status = finding.status.upper()
        target_status = current_status
        resolved_at = finding.resolved_at

        # Validate status transition
        if data.status is not None:
            raw_target = data.status.upper()
            if raw_target not in STATUS_MAP:
                raise ValidationException(f"Unknown finding status: {data.status}")
            target_status = STATUS_MAP[raw_target]

            allowed = VALID_STATUS_TRANSITIONS.get(current_status, set())
            if target_status not in allowed:
                raise ValidationException(
                    f"Invalid status transition from {current_status} to {target_status}"
                )

            # Set or clear resolved_at
            if target_status == "RESOLVED":
                resolved_at = datetime.now(timezone.utc)
            elif target_status in ("OPEN", "IN_PROGRESS", "FALSE_POSITIVE"):
                resolved_at = None

        # Validate assigned user if provided
        assigned_user_obj = None
        if data.assigned_to:
            user_stmt = select(User).where(User.id == coerce_uuid(data.assigned_to))
            user_res = await session.execute(user_stmt)
            assigned_user_obj = user_res.scalar_one_or_none()
            if not assigned_user_obj:
                raise NotFoundException("User", data.assigned_to)

        notes = data.get_notes()

        updated = await FindingRepository.update_status(
            session=session,
            finding=finding,
            status=target_status,
            notes=notes,
            assigned_to=data.assigned_to,
            resolved_at=resolved_at,
        )

        # Audit event emission
        await AuditService.log_event(
            session=session,
            action="UPDATE_FINDING",
            resource_type="Finding",
            resource_id=finding.id,
            user_id=user.id,
            user_email=user.email,
            details={
                "findingId": str(finding.id),
                "title": finding.title,
                "previousStatus": current_status,
                "newStatus": target_status,
                "assignedTo": data.assigned_to,
                "notes": notes,
                "resolvedAt": resolved_at.isoformat() if resolved_at else None,
            },
            ip_address=ip_address,
            user_agent=user_agent,
            status="success",
        )

        # Create notifications when appropriate:
        # 1. When finding is resolved, notify user/auditors
        if target_status == "RESOLVED" and current_status != "RESOLVED":
            await NotificationService.create_notification(
                session=session,
                user_id=user.id,
                type="SYSTEM",
                title=f"Finding Resolved: {finding.title}",
                message=f"Finding '{finding.title}' has been verified and marked as RESOLVED.",
                metadata={"findingId": str(finding.id), "status": "RESOLVED"},
            )

        # 2. When assigned to a user, notify the assignee
        if data.assigned_to and assigned_user_obj and str(assigned_user_obj.id) != str(user.id):
            await NotificationService.create_notification(
                session=session,
                user_id=assigned_user_obj.id,
                type="SYSTEM",
                title=f"Finding Assigned: {finding.title}",
                message=f"You have been assigned to investigate finding '{finding.title}'.",
                metadata={"findingId": str(finding.id), "assignedBy": str(user.id)},
            )

        # 3. When finding status is updated
        if target_status != current_status:
            await NotificationService.notify_finding_status_updated(
                session=session,
                user_id=user.id,
                finding=finding,
                old_status=current_status,
                new_status=target_status,
            )

        return updated

    @staticmethod
    async def update_status(
        session: AsyncSession,
        user: User,
        finding_id: str,
        data: UpdateFindingStatusRequest,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> Finding:
        return await FindingService.update_finding(
            session=session,
            user=user,
            finding_id=finding_id,
            data=data,
            ip_address=ip_address,
            user_agent=user_agent,
        )
