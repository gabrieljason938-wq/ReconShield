import uuid
from typing import Optional, TYPE_CHECKING
from sqlalchemy import ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from backend.app.db.base import Base, CoerceUUID, JSONType, TimestampMixin

if TYPE_CHECKING:
    from backend.app.models.assessment import Assessment


class Report(Base, TimestampMixin):
    __tablename__ = "reports"

    id: Mapped[uuid.UUID] = mapped_column(
        CoerceUUID, primary_key=True, default=uuid.uuid4
    )
    assessment_id: Mapped[uuid.UUID] = mapped_column(
        CoerceUUID,
        ForeignKey("assessments.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    report_number: Mapped[str] = mapped_column(
        String(64), unique=True, index=True, nullable=False
    )
    generated_by: Mapped[Optional[uuid.UUID]] = mapped_column(
        CoerceUUID,
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    findings_summary: Mapped[Optional[dict]] = mapped_column(JSONType, nullable=True)
    snapshot_data: Mapped[Optional[dict]] = mapped_column(JSONType, nullable=True)
    download_url: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)

    assessment: Mapped["Assessment"] = relationship("Assessment", back_populates="reports", lazy="selectin")

    # Backward compatibility properties
    @property
    def report_id(self) -> str:
        return self.report_number

    @property
    def findings_count(self) -> int:
        if self.snapshot_data and "findings_by_severity" in self.snapshot_data:
            counts = self.snapshot_data["findings_by_severity"].get("counts", {})
            return sum(counts.values())
        if self.findings_summary:
            return sum(self.findings_summary.values())
        if "assessment" in self.__dict__ and self.assessment:
            return self.assessment.findings_count
        return getattr(self, "_findings_count_val", 0)

    @findings_count.setter
    def findings_count(self, val: int) -> None:
        self._findings_count_val = val

    @property
    def target_url(self) -> str:
        if self.snapshot_data and "metadata" in self.snapshot_data:
            return self.snapshot_data["metadata"].get("target_url", "")
        if "assessment" in self.__dict__ and self.assessment:
            return self.assessment.target_url
        return getattr(self, "_target_url_val", "")

    @target_url.setter
    def target_url(self, val: str) -> None:
        self._target_url_val = val

    @property
    def generated_at(self):
        return self.created_at

    @property
    def profile(self) -> str:
        if self.snapshot_data and "metadata" in self.snapshot_data:
            return self.snapshot_data["metadata"].get("profile", "standard")
        if "assessment" in self.__dict__ and self.assessment:
            return self.assessment.profile
        return getattr(self, "_profile_val", "standard")

    @profile.setter
    def profile(self, val: str) -> None:
        self._profile_val = val

    @property
    def formats(self) -> list:
        return ["pdf", "csv", "json"]

    @property
    def critical_count(self) -> int:
        if self.snapshot_data and "findings_by_severity" in self.snapshot_data:
            c = self.snapshot_data["findings_by_severity"].get("counts", {})
            return c.get("CRITICAL", c.get("critical", 0))
        if self.findings_summary:
            return self.findings_summary.get("CRITICAL", self.findings_summary.get("critical", 0))
        if "assessment" in self.__dict__ and self.assessment:
            return self.assessment.critical_count
        return 0

    @property
    def high_count(self) -> int:
        if self.snapshot_data and "findings_by_severity" in self.snapshot_data:
            c = self.snapshot_data["findings_by_severity"].get("counts", {})
            return c.get("HIGH", c.get("high", 0))
        if self.findings_summary:
            return self.findings_summary.get("HIGH", self.findings_summary.get("high", 0))
        if "assessment" in self.__dict__ and self.assessment:
            return self.assessment.high_count
        return 0

    @property
    def medium_count(self) -> int:
        if self.snapshot_data and "findings_by_severity" in self.snapshot_data:
            c = self.snapshot_data["findings_by_severity"].get("counts", {})
            return c.get("MEDIUM", c.get("medium", 0))
        if self.findings_summary:
            return self.findings_summary.get("MEDIUM", self.findings_summary.get("medium", 0))
        if "assessment" in self.__dict__ and self.assessment:
            return self.assessment.medium_count
        return 0

    @property
    def low_count(self) -> int:
        if self.snapshot_data and "findings_by_severity" in self.snapshot_data:
            c = self.snapshot_data["findings_by_severity"].get("counts", {})
            return c.get("LOW", c.get("low", 0))
        if self.findings_summary:
            return self.findings_summary.get("LOW", self.findings_summary.get("low", 0))
        if "assessment" in self.__dict__ and self.assessment:
            return self.assessment.low_count
        return 0

    @property
    def informational_count(self) -> int:
        if self.snapshot_data and "findings_by_severity" in self.snapshot_data:
            c = self.snapshot_data["findings_by_severity"].get("counts", {})
            return c.get("INFO", c.get("info", 0))
        if self.findings_summary:
            return self.findings_summary.get("INFO", self.findings_summary.get("info", 0))
        if "assessment" in self.__dict__ and self.assessment:
            return self.assessment.informational_count
        return 0

    def __repr__(self) -> str:
        return f"<Report {self.report_number} (assessment={self.assessment_id})>"
