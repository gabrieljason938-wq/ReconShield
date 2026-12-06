from datetime import datetime
from typing import Any, List, Literal, Optional
from pydantic import Field, field_validator
from backend.app.schemas.assessment import Severity
from backend.app.schemas.common import BaseSchema

FindingStatus = Literal[
    "open",
    "in_review",
    "in_progress",
    "remediated",
    "resolved",
    "accepted",
    "false_positive",
]
Verification = Literal["confirmed", "potential_match", "unverified"]


class VulnerabilityReferenceResponse(BaseSchema):
    id: str
    cve_id: Optional[str] = None
    affected_versions: Optional[str] = None
    reference_url: str

    @field_validator("id", mode="before")
    @classmethod
    def serialize_id(cls, v: Any) -> str:
        from backend.app.db.base import format_uuid
        return format_uuid(v)


class FindingResponse(BaseSchema):
    id: str
    assessment_id: str
    asset_id: Optional[str] = None
    title: str
    severity: Severity
    status: FindingStatus
    verification: Verification = "confirmed"
    confidence: Optional[str] = "CONFIRMED"
    endpoint: Optional[str] = None
    evidence: Optional[str] = None
    impact: Optional[str] = None
    recommendation: Optional[str] = None
    detection_method: Optional[str] = None
    cve: Optional[str] = None
    cvss: Optional[float] = Field(default=None, ge=0.0, le=10.0)
    remediation: List[str] = Field(default_factory=list)
    notes: Optional[str] = None
    assigned_to: Optional[str] = None
    resolved_at: Optional[datetime] = None
    detected_at: datetime
    updated_at: datetime
    references: Optional[List[str]] = Field(default_factory=list)
    vulnerability_references: Optional[List[VulnerabilityReferenceResponse]] = Field(default_factory=list)
    tags: Optional[List[str]] = Field(default_factory=list)

    @field_validator("id", "assessment_id", "asset_id", "assigned_to", mode="before")
    @classmethod
    def serialize_ids(cls, v: Any) -> Any:
        if v is not None:
            from backend.app.db.base import format_uuid
            return format_uuid(v)
        return v

    @field_validator("status", mode="before")
    @classmethod
    def normalize_status(cls, v: Any) -> str:
        if isinstance(v, str):
            s = v.lower()
            if s == "resolved":
                return "remediated"
            return s
        return v

    @field_validator("severity", mode="before")
    @classmethod
    def normalize_severity(cls, v: Any) -> str:
        if isinstance(v, str):
            s = v.lower()
            if s == "info":
                return "informational"
            return s
        return v


class UpdateFindingRequest(BaseSchema):
    status: Optional[FindingStatus] = None
    notes: Optional[str] = None
    remediation_notes: Optional[str] = Field(default=None, alias="remediationNotes")
    assigned_to: Optional[str] = Field(default=None, alias="assignedTo")

    def get_notes(self) -> Optional[str]:
        return self.notes if self.notes is not None else self.remediation_notes


class UpdateFindingStatusRequest(BaseSchema):
    status: FindingStatus
    notes: Optional[str] = None
    remediation_notes: Optional[str] = Field(default=None, alias="remediationNotes")
    assigned_to: Optional[str] = Field(default=None, alias="assignedTo")

    def get_notes(self) -> Optional[str]:
        return self.notes if self.notes is not None else self.remediation_notes
