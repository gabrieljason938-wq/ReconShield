from typing import Any, List, Optional, Tuple, Union
from sqlalchemy.ext.asyncio import AsyncSession
from backend.app.core.exceptions import NotFoundException
from backend.app.db.base import coerce_uuid, format_uuid
from backend.app.models.notification import Notification
from backend.app.repositories.notification_repository import NotificationRepository


class NotificationService:
    @staticmethod
    async def list_notifications(
        session: AsyncSession,
        user_id: Optional[Union[str, Any]] = None,
        unread: Optional[bool] = None,
        page: int = 1,
        page_size: int = 20,
    ) -> Tuple[List[Notification], int]:
        uid_str = str(user_id) if user_id is not None else None
        return await NotificationRepository.list_notifications(
            session=session,
            user_id=uid_str,
            unread=unread,
            page=page,
            page_size=page_size,
        )

    @staticmethod
    async def get_notification(
        session: AsyncSession, notification_id: str, user_id: Optional[Union[str, Any]] = None
    ) -> Notification:
        notif = await NotificationRepository.get_by_id(session, notification_id)
        if not notif:
            raise NotFoundException("Notification", notification_id)
        if user_id and str(notif.user_id) != str(coerce_uuid(user_id)):
            raise NotFoundException("Notification", notification_id)
        return notif

    @staticmethod
    async def mark_as_read(
        session: AsyncSession, notification_id: str, user_id: Optional[Union[str, Any]] = None
    ) -> bool:
        # Check if notification exists and belongs to user
        notif = await NotificationRepository.get_by_id(session, notification_id)
        if not notif:
            raise NotFoundException("Notification", notification_id)
        if user_id and str(notif.user_id) != str(coerce_uuid(user_id)):
            # Notification belongs to another user — return NotFound to preserve privacy
            raise NotFoundException("Notification", notification_id)

        uid_str = str(user_id) if user_id is not None else None
        return await NotificationRepository.mark_as_read(
            session=session, notification_id=notification_id, user_id=uid_str
        )

    @staticmethod
    async def mark_all_as_read(session: AsyncSession, user_id: Optional[Union[str, Any]] = None) -> int:
        uid_str = str(user_id) if user_id is not None else None
        return await NotificationRepository.mark_all_as_read(session=session, user_id=uid_str)

    @staticmethod
    async def create_notification(
        session: AsyncSession,
        user_id: Union[str, Any],
        type: str,
        title: str,
        message: str,
        metadata: Optional[dict] = None,
    ) -> Notification:
        notif = Notification(
            user_id=coerce_uuid(user_id),
            type=type,
            title=title,
            message=message,
            notification_metadata=metadata,
        )
        return await NotificationRepository.create(session, notif)

    @staticmethod
    async def notify_assessment_completed(
        session: AsyncSession,
        user_id: Union[str, Any],
        assessment: Any,
    ) -> Notification:
        findings_count = getattr(assessment, "findings_count", 0)
        critical_count = getattr(assessment, "critical_count", 0)
        target = getattr(assessment, "target_url", "target")
        report_num = getattr(assessment, "report_id", format_uuid(assessment.id))

        crit_text = f" with {critical_count} Critical finding(s)" if critical_count > 0 else ""
        return await NotificationService.create_notification(
            session=session,
            user_id=user_id,
            type="ASSESSMENT_COMPLETED",
            title=f"Assessment Completed: {report_num}",
            message=f"Assessment on {target} has finished successfully{crit_text}.",
            metadata={
                "resource_id": format_uuid(assessment.id),
                "resource_type": "Assessment",
                "findings_count": findings_count,
                "critical_count": critical_count,
            },
        )

    @staticmethod
    async def notify_assessment_failed(
        session: AsyncSession,
        user_id: Union[str, Any],
        assessment: Any,
        error_message: Optional[str] = None,
    ) -> Notification:
        target = getattr(assessment, "target_url", "target")
        err_snippet = f": {error_message}" if error_message else "."
        return await NotificationService.create_notification(
            session=session,
            user_id=user_id,
            type="ASSESSMENT_FAILED",
            title=f"Assessment Failed on {target}",
            message=f"Assessment probe encountered a failure{err_snippet}",
            metadata={
                "resource_id": format_uuid(assessment.id),
                "resource_type": "Assessment",
                "error": error_message,
            },
        )

    @staticmethod
    async def notify_high_risk_finding(
        session: AsyncSession,
        user_id: Union[str, Any],
        finding: Any,
        assessment: Any,
    ) -> Notification:
        sev = getattr(finding, "severity", "HIGH").upper()
        title = getattr(finding, "title", "Vulnerability")
        target = getattr(assessment, "target_url", "")
        return await NotificationService.create_notification(
            session=session,
            user_id=user_id,
            type="HIGH_RISK_FINDING",
            title=f"{sev.title()} Risk Finding Detected",
            message=f"{sev.title()} vulnerability '{title}' flagged on {target}.",
            metadata={
                "resource_id": format_uuid(finding.id),
                "resource_type": "Finding",
                "assessment_id": format_uuid(assessment.id),
                "severity": sev,
            },
        )

    @staticmethod
    async def notify_finding_status_updated(
        session: AsyncSession,
        user_id: Union[str, Any],
        finding: Any,
        old_status: str,
        new_status: str,
    ) -> Notification:
        title = getattr(finding, "title", "Finding")
        return await NotificationService.create_notification(
            session=session,
            user_id=user_id,
            type="FINDING_STATUS_UPDATED",
            title=f"Finding Status Updated: {title}",
            message=f"Finding '{title}' transitioned from {old_status} to {new_status}.",
            metadata={
                "resource_id": format_uuid(finding.id),
                "resource_type": "Finding",
                "old_status": old_status,
                "new_status": new_status,
            },
        )
