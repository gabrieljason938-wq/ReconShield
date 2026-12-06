from datetime import datetime
from typing import Any, List, Literal, Optional
from pydantic import Field, field_validator
from backend.app.schemas.common import BaseSchema

Severity = Literal["critical", "high", "medium", "low", "informational", "passed"]
AssessmentStatus = Literal["draft", "queued", "running", "completed", "failed", "cancelled"]
StepState = Literal["pending", "in_progress", "completed", "failed", "skipped"]
ScanProfile = Literal[
    "surface",
    "standard",
    "deep",
    "api_only",
    "basic",
    "extended",
    "BASIC",
    "EXTENDED_LAB",
]

ALLOWED_SCAN_PROFILES = {
    "basic": "BASIC",
    "standard": "BASIC",
    "surface": "BASIC",
    "api_only": "BASIC",
    "extended": "EXTENDED_LAB",
    "deep": "EXTENDED_LAB",
    "extended_lab": "EXTENDED_LAB",
    "BASIC": "BASIC",
    "EXTENDED_LAB": "EXTENDED_LAB",
}


class AssessmentStepResponse(BaseSchema):
    key: str
    label: str
    state: StepState
    message: Optional[str] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    duration_seconds: Optional[int] = None


class AssessmentResponse(BaseSchema):
    id: str
    report_id: str
    target_url: str
    profile: ScanProfile
    status: AssessmentStatus
    started_at: Optional[datetime] = None
    finished_at: Optional[datetime] = None
    progress: int = Field(..., ge=0, le=100)
    steps: List[AssessmentStepResponse] = Field(default_factory=list)
    highest_severity: Optional[Severity] = None
    findings_count: int = 0
    critical_count: int = 0
    high_count: int = 0
    medium_count: int = 0
    low_count: int = 0
    informational_count: int = 0
    assets_discovered: int = 0
    initiated_by: str
    notes: Optional[str] = None
    error_message: Optional[str] = None

    @field_validator("id", mode="before")
    @classmethod
    def serialize_id(cls, v: Any) -> str:
        from backend.app.db.base import format_uuid
        return format_uuid(v)

    @field_validator("status", mode="before")
    @classmethod
    def normalize_status(cls, v: Any) -> str:
        if isinstance(v, str):
            return v.lower()
        return v


class CreateAssessmentRequest(BaseSchema):
    target_url: str
    profile: ScanProfile = "standard"
    authorized: Optional[bool] = True
    notes: Optional[str] = None
    enable_ssl_check: bool = True
    enable_port_scan: bool = True
    enable_header_analysis: bool = True

    @field_validator("target_url")
    @classmethod
    def validate_url(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("Target URL cannot be empty")
        return v.strip()

    @field_validator("profile")
    @classmethod
    def validate_scan_profile(cls, v: str) -> str:
        if not v or v not in ALLOWED_SCAN_PROFILES:
            raise ValueError(
                f"Invalid scan profile '{v}'. Only BASIC and EXTENDED_LAB profiles are permitted (no unrestricted scan modes)."
            )
        return v
