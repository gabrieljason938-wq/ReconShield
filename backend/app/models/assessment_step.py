import uuid
from datetime import datetime
from typing import Optional, TYPE_CHECKING
from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship
from backend.app.db.base import Base, CoerceUUID, TimestampMixin

if TYPE_CHECKING:
    from backend.app.models.assessment import Assessment


class AssessmentStep(Base, TimestampMixin):
    __tablename__ = "assessment_steps"

    id: Mapped[uuid.UUID] = mapped_column(
        CoerceUUID, primary_key=True, default=uuid.uuid4
    )
    assessment_id: Mapped[uuid.UUID] = mapped_column(
        CoerceUUID,
        ForeignKey("assessments.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    step_key: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    label: Mapped[str] = mapped_column(String(128), nullable=False)
    state: Mapped[str] = mapped_column(
        String(32), default="pending", nullable=False
    )
    message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    started_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    finished_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    duration_seconds: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    order_index: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    assessment: Mapped["Assessment"] = relationship(
        "Assessment", back_populates="steps"
    )

    __table_args__ = (
        UniqueConstraint("assessment_id", "step_key", name="uq_assessment_step_key"),
        CheckConstraint(
            "state IN ('pending', 'in_progress', 'completed', 'failed', 'skipped')",
            name="chk_step_state",
        ),
    )

    @property
    def key(self) -> str:
        return self.step_key

    @key.setter
    def key(self, val: str) -> None:
        self.step_key = val

    @property
    def completed_at(self) -> Optional[datetime]:
        return self.finished_at

    @completed_at.setter
    def completed_at(self, val: Optional[datetime]) -> None:
        self.finished_at = val

    def __repr__(self) -> str:
        return f"<AssessmentStep {self.step_key} state={self.state}>"
