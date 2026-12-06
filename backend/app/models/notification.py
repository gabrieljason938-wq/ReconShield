import uuid
from enum import Enum
from typing import Optional, TYPE_CHECKING
from sqlalchemy import Boolean, CheckConstraint, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship, validates
from backend.app.db.base import Base, CoerceUUID, JSONType, TimestampMixin

if TYPE_CHECKING:
    from backend.app.models.user import User


class NotificationType(str, Enum):
    ASSESSMENT_COMPLETED = "ASSESSMENT_COMPLETED"
    ASSESSMENT_FAILED = "ASSESSMENT_FAILED"
    HIGH_RISK_FINDING = "HIGH_RISK_FINDING"
    FINDING_STATUS_UPDATED = "FINDING_STATUS_UPDATED"
    SYSTEM = "SYSTEM"


class Notification(Base, TimestampMixin):
    __tablename__ = "notifications"

    id: Mapped[uuid.UUID] = mapped_column(
        CoerceUUID, primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        CoerceUUID,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    type: Mapped[str] = mapped_column(String(32), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    is_read: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False, index=True
    )
    # Stored as column 'metadata' in SQL
    notification_metadata: Mapped[Optional[dict]] = mapped_column(
        "metadata", JSONType, nullable=True
    )

    user: Mapped["User"] = relationship("User", back_populates="notifications")

    __table_args__ = (
        CheckConstraint(
            "type IN ('ASSESSMENT_COMPLETED', 'ASSESSMENT_FAILED', 'HIGH_RISK_FINDING', 'FINDING_STATUS_UPDATED', 'SYSTEM')",
            name="chk_notification_type",
        ),
    )

    @validates("type")
    def validate_type(self, key: str, value: object) -> str:
        if isinstance(value, str):
            val_upper = value.upper()
            mapping = {
                "ASSESSMENT_COMPLETE": "ASSESSMENT_COMPLETED",
                "ASSESSMENT_COMPLETED": "ASSESSMENT_COMPLETED",
                "ASSESSMENT_FAILED": "ASSESSMENT_FAILED",
                "HIGH_RISK_FINDING": "HIGH_RISK_FINDING",
                "FINDING_ADDED": "HIGH_RISK_FINDING",
                "FINDING_STATUS_UPDATED": "FINDING_STATUS_UPDATED",
                "FINDING_UPDATED": "FINDING_STATUS_UPDATED",
                "SYSTEM": "SYSTEM",
            }
            return mapping.get(val_upper, val_upper)
        return "SYSTEM"

    @property
    def resource_id(self) -> Optional[str]:
        if self.notification_metadata and isinstance(self.notification_metadata, dict):
            return self.notification_metadata.get("resource_id") or self.notification_metadata.get("resourceId") or self.notification_metadata.get("findingId")
        return None

    @property
    def resource_type(self) -> Optional[str]:
        if self.notification_metadata and isinstance(self.notification_metadata, dict):
            return self.notification_metadata.get("resource_type") or self.notification_metadata.get("resourceType")
        return None

    @property
    def notification_type(self) -> str:
        return self.type

    @notification_type.setter
    def notification_type(self, val: str) -> None:
        self.type = val

    def __repr__(self) -> str:
        return f"<Notification {self.title} [{self.type}] (read={self.is_read})>"
