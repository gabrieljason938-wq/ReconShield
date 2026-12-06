import uuid
from datetime import datetime
from typing import List, Optional, TYPE_CHECKING
from sqlalchemy import Boolean, DateTime, String
from sqlalchemy.orm import Mapped, mapped_column, relationship, validates
from backend.app.db.base import Base, CoerceUUID, TimestampMixin

if TYPE_CHECKING:
    from backend.app.models.assessment import Assessment
    from backend.app.models.audit_log import AuditLog
    from backend.app.models.notification import Notification
    from backend.app.models.remediation import Remediation
    from backend.app.models.role import Role


class User(Base, TimestampMixin):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(
        CoerceUUID, primary_key=True, default=uuid.uuid4
    )
    email: Mapped[str] = mapped_column(
        String(255), unique=True, index=True, nullable=False
    )
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    last_login_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    # Relationships
    roles: Mapped[List["Role"]] = relationship(
        "Role", secondary="user_roles", back_populates="users", lazy="selectin"
    )
    assessments: Mapped[List["Assessment"]] = relationship(
        "Assessment", back_populates="creator", foreign_keys="Assessment.created_by"
    )
    remediations: Mapped[List["Remediation"]] = relationship(
        "Remediation", back_populates="assignee", foreign_keys="Remediation.assigned_to"
    )
    notifications: Mapped[List["Notification"]] = relationship(
        "Notification", back_populates="user", cascade="all, delete-orphan"
    )
    audit_logs: Mapped[List["AuditLog"]] = relationship(
        "AuditLog", back_populates="user"
    )

    @validates("email")
    def validate_email(self, key: str, address: str) -> str:
        if not address:
            raise ValueError("Email cannot be empty")
        return address.lower().strip()

    # Backward compatibility properties
    @property
    def name(self) -> str:
        return self.full_name

    @name.setter
    def name(self, val: str) -> None:
        self.full_name = val

    @property
    def hashed_password(self) -> str:
        return self.password_hash

    @hashed_password.setter
    def hashed_password(self, val: str) -> None:
        self.password_hash = val

    @property
    def role(self) -> str:
        if self.roles:
            r = self.roles[0].name.lower()
            if r == "assessor":
                return "security_assessor"
            return r
        return "viewer"

    @role.setter
    def role(self, val: str) -> None:
        pass

    @property
    def avatar_initials(self) -> str:
        parts = self.full_name.strip().split()
        if len(parts) >= 2:
            return f"{parts[0][0]}{parts[1][0]}".upper()
        elif parts:
            return parts[0][:2].upper()
        return "RS"

    @property
    def organization_name(self) -> str:
        return "ReconShield Security"

    def __repr__(self) -> str:
        return f"<User {self.email} ({self.full_name})>"
