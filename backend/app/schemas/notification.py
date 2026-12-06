from datetime import datetime
from typing import Any, Literal, Optional
from pydantic import field_validator
from backend.app.schemas.common import BaseSchema

NotificationType = Literal[
    "assessment_complete",
    "assessment_failed",
    "finding_added",
    "finding_updated",
    "report_ready",
    "system",
]


class NotificationResponse(BaseSchema):
    id: str
    type: NotificationType
    title: str
    message: str
    is_read: bool
    created_at: datetime
    resource_id: Optional[str] = None
    resource_type: Optional[str] = None

    @field_validator("id", mode="before")
    @classmethod
    def serialize_id(cls, v: Any) -> str:
        from backend.app.db.base import format_uuid
        return format_uuid(v)

    @field_validator("type", mode="before")
    @classmethod
    def normalize_type(cls, v: Any) -> str:
        if isinstance(v, str):
            mapping = {
                "ASSESSMENT_COMPLETED": "assessment_complete",
                "ASSESSMENT_COMPLETE": "assessment_complete",
                "ASSESSMENT_FAILED": "assessment_failed",
                "HIGH_RISK_FINDING": "finding_added",
                "FINDING_ADDED": "finding_added",
                "FINDING_STATUS_UPDATED": "finding_updated",
                "FINDING_UPDATED": "finding_updated",
                "REPORT_READY": "report_ready",
                "SYSTEM": "system",
            }
            return mapping.get(v.upper(), v.lower() if v.lower() in [
                "assessment_complete",
                "assessment_failed",
                "finding_added",
                "finding_updated",
                "report_ready",
                "system",
            ] else "system")
        return "system"
