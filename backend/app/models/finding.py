import uuid
from datetime import datetime
from enum import Enum
from typing import List, Optional, TYPE_CHECKING
from sqlalchemy import CheckConstraint, Float, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship, validates
from backend.app.db.base import Base, CoerceUUID, TimestampMixin

if TYPE_CHECKING:
    from backend.app.models.assessment import Assessment
    from backend.app.models.asset import Asset
    from backend.app.models.remediation import Remediation
    from backend.app.models.service import Service
    from backend.app.models.vulnerability_reference import VulnerabilityReference


class FindingSeverity(str, Enum):
    CRITICAL = "CRITICAL"
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"
    INFO = "INFO"


class FindingStatus(str, Enum):
    OPEN = "OPEN"
    ACKNOWLEDGED = "ACKNOWLEDGED"
    IN_PROGRESS = "IN_PROGRESS"
    RESOLVED = "RESOLVED"
    ACCEPTED_RISK = "ACCEPTED_RISK"
    FALSE_POSITIVE = "FALSE_POSITIVE"


class Finding(Base, TimestampMixin):
    __tablename__ = "findings"

    id: Mapped[uuid.UUID] = mapped_column(
        CoerceUUID, primary_key=True, default=uuid.uuid4
    )
    assessment_id: Mapped[uuid.UUID] = mapped_column(
        CoerceUUID,
        ForeignKey("assessments.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    asset_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        CoerceUUID,
        ForeignKey("assets.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    service_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        CoerceUUID,
        ForeignKey("services.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    severity: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    status: Mapped[str] = mapped_column(
        String(32), default="OPEN", nullable=False, index=True
    )
    confidence: Mapped[str] = mapped_column(
        String(32), default="CONFIRMED", nullable=False
    )
    cvss_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    evidence: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Relationships
    assessment: Mapped["Assessment"] = relationship("Assessment", back_populates="findings", lazy="selectin")
    asset: Mapped[Optional["Asset"]] = relationship("Asset", back_populates="findings", lazy="selectin")
    service: Mapped[Optional["Service"]] = relationship("Service", back_populates="findings", lazy="selectin")
    vulnerability_references: Mapped[List["VulnerabilityReference"]] = relationship(
        "VulnerabilityReference",
        back_populates="finding",
        cascade="all, delete-orphan",
        lazy="selectin",
    )
    remediations: Mapped[List["Remediation"]] = relationship(
        "Remediation",
        back_populates="finding",
        cascade="all, delete-orphan",
        lazy="selectin",
    )

    __table_args__ = (
        CheckConstraint(
            "severity IN ('CRITICAL', 'HIGH', 'MEDIUM', 'LOW', 'INFO')",
            name="chk_finding_severity",
        ),
        CheckConstraint(
            "status IN ('OPEN', 'ACKNOWLEDGED', 'IN_PROGRESS', 'RESOLVED', 'ACCEPTED_RISK', 'FALSE_POSITIVE')",
            name="chk_finding_status",
        ),
    )

    @validates("severity")
    def validate_severity(self, key: str, value: object) -> str:
        if isinstance(value, str):
            val = value.upper()
            if val in ("INFORMATIONAL", "PASSED"):
                return "INFO"
            return val
        return "INFO"

    @validates("status")
    def validate_status(self, key: str, value: object) -> str:
        if isinstance(value, str):
            val = value.upper()
            stat_map = {
                "REMEDIATED": "RESOLVED",
                "IN_REVIEW": "IN_PROGRESS",
                "ACCEPTED": "ACCEPTED_RISK",
            }
            return stat_map.get(val, val)
        return "OPEN"

    # Backward compatibility properties
    @property
    def cve(self) -> Optional[str]:
        if "vulnerability_references" in self.__dict__ and self.vulnerability_references:
            for ref in self.vulnerability_references:
                if ref.cve_id:
                    return ref.cve_id
        return getattr(self, "_cve_val", None)

    @cve.setter
    def cve(self, val: Optional[str]) -> None:
        self._cve_val = val

    @property
    def cvss(self) -> Optional[float]:
        return self.cvss_score

    @property
    def verification(self) -> str:
        return "confirmed" if self.confidence == "CONFIRMED" else "unverified"

    @property
    def remediation(self) -> List[str]:
        if "remediations" in self.__dict__ and self.remediations:
            notes = [r.resolution_notes for r in self.remediations if r.resolution_notes]
            if notes:
                return notes
        return getattr(self, "_remediation_val", ["Apply latest vendor security patch.", "Review access control configuration."])

    @remediation.setter
    def remediation(self, val: List[str]) -> None:
        self._remediation_val = val

    @property
    def detected_at(self) -> datetime:
        return self.created_at

    @property
    def last_seen(self) -> datetime:
        return self.updated_at

    @last_seen.setter
    def last_seen(self, val: datetime) -> None:
        self.updated_at = val

    @property
    def references(self) -> List[str]:
        if "vulnerability_references" in self.__dict__ and self.vulnerability_references:
            return [r.reference_url for r in self.vulnerability_references]
        return getattr(self, "_references_val", [])

    @references.setter
    def references(self, val: List[str]) -> None:
        self._references_val = val

    @property
    def notes(self) -> Optional[str]:
        if "remediations" in self.__dict__ and self.remediations and self.remediations[0].resolution_notes:
            return self.remediations[0].resolution_notes
        return getattr(self, "_notes_val", None)

    @notes.setter
    def notes(self, val: str) -> None:
        self._notes_val = val
        if "remediations" in self.__dict__ and self.remediations:
            self.remediations[0].resolution_notes = val

    @property
    def endpoint(self) -> str:
        if "asset" in self.__dict__ and self.asset:
            return f"https://{self.asset.hostname}"
        return getattr(self, "_endpoint_val", "")

    @endpoint.setter
    def endpoint(self, val: str) -> None:
        self._endpoint_val = val

    @property
    def detection_method(self) -> Optional[str]:
        return getattr(self, "_detection_method_val", "Automated TLS/Header Analysis")

    @detection_method.setter
    def detection_method(self, val: Optional[str]) -> None:
        self._detection_method_val = val

    @property
    def impact(self) -> Optional[str]:
        return getattr(self, "_impact_val", self.description)

    @impact.setter
    def impact(self, val: Optional[str]) -> None:
        self._impact_val = val

    @property
    def tags(self) -> List[str]:
        return getattr(self, "_tags_val", ["tls", "headers", "misconfiguration"])

    @tags.setter
    def tags(self, val: List[str]) -> None:
        self._tags_val = val

    @property
    def recommendation(self) -> Optional[str]:
        if "remediations" in self.__dict__ and self.remediations and self.remediations[0].resolution_notes:
            return self.remediations[0].resolution_notes
        if self.remediation:
            return self.remediation[0]
        return getattr(self, "_recommendation_val", "Apply latest security patches and adhere to vendor hardening guidelines.")

    @recommendation.setter
    def recommendation(self, val: Optional[str]) -> None:
        self._recommendation_val = val

    @property
    def assigned_to(self) -> Optional[str]:
        if "remediations" in self.__dict__ and self.remediations and self.remediations[0].assigned_to:
            from backend.app.db.base import format_uuid
            return format_uuid(self.remediations[0].assigned_to)
        return getattr(self, "_assigned_to_val", None)

    @assigned_to.setter
    def assigned_to(self, val: Optional[str]) -> None:
        self._assigned_to_val = val

    @property
    def resolved_at(self) -> Optional[datetime]:
        if "remediations" in self.__dict__ and self.remediations and self.remediations[0].resolved_at:
            return self.remediations[0].resolved_at
        return getattr(self, "_resolved_at_val", None)

    @resolved_at.setter
    def resolved_at(self, val: Optional[datetime]) -> None:
        self._resolved_at_val = val

    def __repr__(self) -> str:
        return f"<Finding {self.title} [{self.severity}] (status={self.status})>"
