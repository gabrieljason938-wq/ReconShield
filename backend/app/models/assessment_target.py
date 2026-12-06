from datetime import datetime
import uuid
from typing import Optional, TYPE_CHECKING
from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from backend.app.db.base import Base, CoerceUUID, TimestampMixin

if TYPE_CHECKING:
    from backend.app.models.assessment import Assessment


class AssessmentTarget(Base, TimestampMixin):
    __tablename__ = "assessment_targets"

    id: Mapped[uuid.UUID] = mapped_column(
        CoerceUUID, primary_key=True, default=uuid.uuid4
    )
    assessment_id: Mapped[uuid.UUID] = mapped_column(
        CoerceUUID,
        ForeignKey("assessments.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    url: Mapped[str] = mapped_column(String(512), nullable=False)
    hostname: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    protocol: Mapped[str] = mapped_column(String(16), nullable=False, default="https")
    port: Mapped[int] = mapped_column(Integer, nullable=False, default=443)
    scope_definition: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    authorization_confirmed: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False
    )

    # Ownership Verification
    verification_token: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    verification_status: Mapped[str] = mapped_column(
        String(32), default="UNVERIFIED", nullable=False, index=True
    )
    verification_method: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    verified_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    verification_expires_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    verification_checked_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    verification_error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    assessment: Mapped["Assessment"] = relationship(
        "Assessment", back_populates="targets", foreign_keys=[assessment_id], lazy="selectin"
    )

    def __repr__(self) -> str:
        return f"<AssessmentTarget {self.url} ({self.hostname}:{self.port}) [{self.verification_status}]>"
