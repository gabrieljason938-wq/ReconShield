from datetime import datetime
from typing import Any, List, Literal, Optional
from pydantic import Field, field_validator
from backend.app.schemas.assessment import ScanProfile
from backend.app.schemas.common import BaseSchema

ReportFormat = Literal["pdf", "csv", "json"]


class ReportCreateRequest(BaseSchema):
    assessment_id: str = Field(..., alias="assessmentId")
    summary: Optional[str] = None

    model_config = {
        "populate_by_name": True,
    }


class ReportResponse(BaseSchema):
    id: str
    assessment_id: str
    report_id: str
    generated_at: datetime
    generated_by: str
    summary: Optional[str] = None
    findings_count: int = 0
    critical_count: int = 0
    high_count: int = 0
    medium_count: int = 0
    low_count: int = 0
    informational_count: int = 0
    target_url: str
    profile: ScanProfile
    formats: List[ReportFormat] = Field(default_factory=lambda: ["pdf", "csv", "json"])  # type: ignore[arg-type]
    download_url: Optional[str] = None
    snapshot: Optional[dict] = None

    @field_validator("id", "assessment_id", mode="before")
    @classmethod
    def serialize_ids(cls, v: Any) -> str:
        from backend.app.db.base import format_uuid
        return format_uuid(v)

    @field_validator("generated_by", mode="before")
    @classmethod
    def serialize_generated_by(cls, v: Any) -> str:
        if v is None:
            return "System"
        from backend.app.db.base import format_uuid
        return format_uuid(v)
