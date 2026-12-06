import uuid
from datetime import datetime, timezone
from typing import Optional, TYPE_CHECKING
from sqlalchemy import DateTime, ForeignKey, String
from sqlalchemy.ext.hybrid import hybrid_property
from sqlalchemy.orm import Mapped, mapped_column, relationship, validates
from backend.app.db.base import Base, CoerceUUID, JSONType

if TYPE_CHECKING:
    from backend.app.models.user import User


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[uuid.UUID] = mapped_column(
        CoerceUUID, primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        CoerceUUID,
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    action: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    entity_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    entity_id: Mapped[Optional[str]] = mapped_column(
        String(64), nullable=True, index=True
    )

    @validates("entity_id")
    def validate_entity_id(self, key: str, value: object) -> Optional[str]:
        if value is not None:
            return str(value)
        return None
    # Stored as column 'metadata' in SQL
    log_metadata: Mapped[Optional[dict]] = mapped_column(
        "metadata", JSONType, nullable=True
    )
    ip_address: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
        index=True,
    )

    user: Mapped[Optional["User"]] = relationship("User", back_populates="audit_logs", lazy="selectin")

    # Backward compatibility properties
    @hybrid_property
    def timestamp(self) -> datetime:
        return self.created_at

    @timestamp.setter  # type: ignore[no-redef]
    def timestamp(self, val: datetime) -> None:
        self.created_at = val

    @timestamp.expression  # type: ignore[no-redef]
    def timestamp(cls):
        return cls.created_at

    @property
    def user_email(self) -> Optional[str]:
        if "user" in self.__dict__ and self.user:
            return self.user.email
        if self.log_metadata and isinstance(self.log_metadata, dict) and "user_email" in self.log_metadata:
            return self.log_metadata["user_email"]
        return getattr(self, "_user_email_val", None)

    @user_email.setter
    def user_email(self, val: Optional[str]) -> None:
        self._user_email_val = val
        if self.log_metadata is None:
            self.log_metadata = {}
        if isinstance(self.log_metadata, dict):
            self.log_metadata["user_email"] = val

    @property
    def resource_type(self) -> str:
        return self.entity_type

    @resource_type.setter
    def resource_type(self, val: str) -> None:
        self.entity_type = val

    @property
    def resource_id(self) -> Optional[str]:
        return self.entity_id

    @resource_id.setter
    def resource_id(self, val: Optional[str]) -> None:
        self.entity_id = val

    @property
    def details(self) -> Optional[dict]:
        return self.log_metadata

    @details.setter
    def details(self, val: Optional[dict]) -> None:
        self.log_metadata = val

    @property
    def user_agent(self) -> Optional[str]:
        if self.log_metadata and isinstance(self.log_metadata, dict) and "user_agent" in self.log_metadata:
            return self.log_metadata["user_agent"]
        return getattr(self, "_user_agent_val", None)

    @user_agent.setter
    def user_agent(self, val: Optional[str]) -> None:
        self._user_agent_val = val
        if self.log_metadata is None:
            self.log_metadata = {}
        if isinstance(self.log_metadata, dict):
            self.log_metadata["user_agent"] = val

    @property
    def status(self) -> Optional[str]:
        if self.log_metadata and isinstance(self.log_metadata, dict) and "status" in self.log_metadata:
            return self.log_metadata["status"]
        return getattr(self, "_status_val", "success")

    @status.setter
    def status(self, val: Optional[str]) -> None:
        self._status_val = val
        if self.log_metadata is None:
            self.log_metadata = {}
        if isinstance(self.log_metadata, dict):
            self.log_metadata["status"] = val

    def __repr__(self) -> str:
        return f"<AuditLog {self.action} on {self.entity_type}:{self.entity_id}>"
