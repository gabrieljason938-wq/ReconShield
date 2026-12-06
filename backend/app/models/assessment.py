import uuid
from datetime import datetime
from enum import Enum
from typing import List, Optional, TYPE_CHECKING
from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship, validates
from backend.app.db.base import Base, CoerceUUID, TimestampMixin

if TYPE_CHECKING:
    from backend.app.models.assessment_job import AssessmentJob
    from backend.app.models.assessment_step import AssessmentStep
    from backend.app.models.assessment_target import AssessmentTarget
    from backend.app.models.finding import Finding
    from backend.app.models.report import Report
    from backend.app.models.user import User


class AssessmentType(str, Enum):
    BASIC = "BASIC"
    EXTENDED_LAB = "EXTENDED_LAB"


class AssessmentStatus(str, Enum):
    DRAFT = "DRAFT"
    QUEUED = "QUEUED"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


class Assessment(Base, TimestampMixin):
    __tablename__ = "assessments"

    id: Mapped[uuid.UUID] = mapped_column(
        CoerceUUID, primary_key=True, default=uuid.uuid4
    )
    name: Mapped[str] = mapped_column(String(255), default="Security Assessment", nullable=False)
    created_by: Mapped[Optional[uuid.UUID]] = mapped_column(
        CoerceUUID,
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    target_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        CoerceUUID,
        nullable=True,
        index=True,
    )
    assessment_type: Mapped[str] = mapped_column(
        String(32), default="BASIC", nullable=False
    )
    status: Mapped[str] = mapped_column(
        String(32), default="DRAFT", nullable=False, index=True
    )
    authorization_confirmed: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False
    )
    started_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True, index=True
    )
    completed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Relationships
    creator: Mapped[Optional["User"]] = relationship(
        "User", back_populates="assessments", foreign_keys=[created_by], lazy="selectin"
    )
    targets: Mapped[List["AssessmentTarget"]] = relationship(
        "AssessmentTarget", back_populates="assessment", cascade="all, delete-orphan", lazy="selectin"
    )
    jobs: Mapped[List["AssessmentJob"]] = relationship(
        "AssessmentJob", back_populates="assessment", cascade="all, delete-orphan", lazy="selectin"
    )
    findings: Mapped[List["Finding"]] = relationship(
        "Finding", back_populates="assessment", cascade="all, delete-orphan", lazy="selectin"
    )
    reports: Mapped[List["Report"]] = relationship(
        "Report", back_populates="assessment", cascade="all, delete-orphan", lazy="selectin"
    )
    steps: Mapped[List["AssessmentStep"]] = relationship(
        "AssessmentStep",
        back_populates="assessment",
        cascade="all, delete-orphan",
        order_by="AssessmentStep.order_index",
        lazy="selectin",
    )

    __table_args__ = (
        CheckConstraint(
            "assessment_type IN ('BASIC', 'EXTENDED_LAB')",
            name="chk_assessment_type",
        ),
        CheckConstraint(
            "status IN ('DRAFT', 'QUEUED', 'RUNNING', 'COMPLETED', 'FAILED', 'CANCELLED')",
            name="chk_assessment_status",
        ),
    )

    @validates("status")
    def validate_status(self, key: str, value: object) -> str:
        if isinstance(value, str):
            return value.upper()
        return "DRAFT"

    @validates("assessment_type")
    def validate_assessment_type(self, key: str, value: object) -> str:
        if isinstance(value, str):
            val = value.upper()
            if val in ("BASIC", "SURFACE", "STANDARD", "API_ONLY"):
                return "BASIC"
            if val in ("EXTENDED_LAB", "EXTENDED", "DEEP"):
                return "EXTENDED_LAB"
            return val
        return "BASIC"

    # Backward compatibility properties
    @property
    def notes(self) -> Optional[str]:
        return getattr(self, "_notes_val", None)

    @notes.setter
    def notes(self, val: Optional[str]) -> None:
        self._notes_val = val

    @property
    def finished_at(self) -> Optional[datetime]:
        return self.completed_at

    @finished_at.setter
    def finished_at(self, val: Optional[datetime]) -> None:
        self.completed_at = val

    @property
    def target_url(self) -> str:
        if "targets" in self.__dict__ and self.targets:
            return self.targets[0].url
        return getattr(self, "_target_url_val", "")

    @target_url.setter
    def target_url(self, val: str) -> None:
        self._target_url_val = val

    @property
    def report_id(self) -> str:
        if "reports" in self.__dict__ and self.reports:
            return self.reports[0].report_number
        return getattr(self, "_report_id_val", f"RS-2026-{str(self.id)[:4].upper()}")

    @report_id.setter
    def report_id(self, val: str) -> None:
        self._report_id_val = val

    @property
    def profile(self) -> str:
        return getattr(self, "_profile_val", "standard" if self.assessment_type == "BASIC" else "deep")

    @profile.setter
    def profile(self, val: str) -> None:
        self._profile_val = val
        if val in ("extended", "deep", "EXTENDED_LAB"):
            self.assessment_type = "EXTENDED_LAB"
        else:
            self.assessment_type = "BASIC"

    @property
    def progress(self) -> int:
        if hasattr(self, "_progress_val"):
            return self._progress_val
        st = (self.status or "").upper()
        if st == "COMPLETED":
            return 100
        elif st == "RUNNING":
            return 50
        elif st in ("QUEUED", "DRAFT"):
            return 0
        return 0

    @progress.setter
    def progress(self, val: int) -> None:
        self._progress_val = val

    @property
    def highest_severity(self) -> Optional[str]:
        if "findings" not in self.__dict__ or not self.findings:
            return getattr(self, "_highest_severity_val", None)
        severities = [f.severity for f in self.findings]
        for s in ("CRITICAL", "HIGH", "MEDIUM", "LOW", "INFO"):
            if s in severities:
                return s.lower()
        return None

    @highest_severity.setter
    def highest_severity(self, val: Optional[str]) -> None:
        self._highest_severity_val = val

    @property
    def findings_count(self) -> int:
        if "findings" in self.__dict__ and self.findings:
            return len(self.findings)
        return getattr(self, "_findings_count_val", 0)

    @findings_count.setter
    def findings_count(self, val: int) -> None:
        self._findings_count_val = val

    @property
    def critical_count(self) -> int:
        if "findings" in self.__dict__ and self.findings:
            return sum(1 for f in self.findings if f.severity == "CRITICAL")
        return getattr(self, "_critical_count_val", 0)

    @critical_count.setter
    def critical_count(self, val: int) -> None:
        self._critical_count_val = val

    @property
    def high_count(self) -> int:
        if "findings" in self.__dict__ and self.findings:
            return sum(1 for f in self.findings if f.severity == "HIGH")
        return getattr(self, "_high_count_val", 0)

    @high_count.setter
    def high_count(self, val: int) -> None:
        self._high_count_val = val

    @property
    def medium_count(self) -> int:
        if "findings" in self.__dict__ and self.findings:
            return sum(1 for f in self.findings if f.severity == "MEDIUM")
        return getattr(self, "_medium_count_val", 0)

    @medium_count.setter
    def medium_count(self, val: int) -> None:
        self._medium_count_val = val

    @property
    def low_count(self) -> int:
        if "findings" in self.__dict__ and self.findings:
            return sum(1 for f in self.findings if f.severity == "LOW")
        return getattr(self, "_low_count_val", 0)

    @low_count.setter
    def low_count(self, val: int) -> None:
        self._low_count_val = val

    @property
    def informational_count(self) -> int:
        if "findings" in self.__dict__ and self.findings:
            return sum(1 for f in self.findings if f.severity == "INFO")
        return getattr(self, "_informational_count_val", 0)

    @informational_count.setter
    def informational_count(self, val: int) -> None:
        self._informational_count_val = val

    @property
    def assets_discovered(self) -> int:
        if "findings" in self.__dict__ and self.findings:
            return len(set(f.asset_id for f in self.findings if f.asset_id))
        return getattr(self, "_assets_discovered_val", 0)

    @assets_discovered.setter
    def assets_discovered(self, val: int) -> None:
        self._assets_discovered_val = val

    @property
    def initiated_by(self) -> str:
        if "creator" in self.__dict__ and self.creator:
            return self.creator.full_name
        return getattr(self, "_initiated_by_val", "Security Assessor")

    @initiated_by.setter
    def initiated_by(self, val: str) -> None:
        self._initiated_by_val = val

    def __repr__(self) -> str:
        return f"<Assessment {self.name} [{self.status}] (id={self.id})>"
