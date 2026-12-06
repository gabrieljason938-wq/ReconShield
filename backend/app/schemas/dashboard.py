from datetime import datetime
from typing import Any, List, Optional
from pydantic import Field, field_validator
from backend.app.schemas.common import BaseSchema


class SeverityDistribution(BaseSchema):
    critical: int = 0
    high: int = 0
    medium: int = 0
    low: int = 0
    informational: int = 0


class SeverityDistributionResponse(BaseSchema):
    critical: int = 0
    high: int = 0
    medium: int = 0
    low: int = 0
    informational: int = 0


class ActivityItem(BaseSchema):
    id: str
    type: str
    message: str
    timestamp: datetime

    @field_validator("id", mode="before")
    @classmethod
    def serialize_id(cls, v: Any) -> str:
        from backend.app.db.base import format_uuid
        return format_uuid(v)


class DashboardSummaryResponse(BaseSchema):
    total_assessments: int = 0
    assets_discovered: int = 0
    vulnerabilities_found: int = 0
    high_risk_findings: int = 0
    posture_score: Optional[int] = None
    posture_score_reason: Optional[str] = None


class RecentAssessmentItem(BaseSchema):
    id: str
    target: str
    date: datetime
    findings_count: int = 0
    highest_severity: Optional[str] = None
    status: str

    @field_validator("id", mode="before")
    @classmethod
    def serialize_id(cls, v: Any) -> str:
        from backend.app.db.base import format_uuid
        return format_uuid(v)

    @field_validator("highest_severity", mode="before")
    @classmethod
    def normalize_sev(cls, v: Any) -> Optional[str]:
        if isinstance(v, str):
            s = v.lower()
            if s == "info":
                return "informational"
            return s
        return v


class RemediationProgressResponse(BaseSchema):
    open: int = 0
    resolved: int = 0
    accepted_risk: int = 0
    total: int = 0


class DashboardStatsResponse(BaseSchema):
    total_assessments: int = 0
    assets_discovered: int = 0
    findings_count: int = 0
    high_risk_findings: int = 0
    security_posture_score: int = Field(default=100, ge=0, le=100)
    posture_label: str = "Good"
    posture_rank: str = "Top 15% in industry"
    new_assessments_this_month: int = 0
    new_assets_this_month: int = 0
    active_scans: int = 0
    distribution: SeverityDistribution = Field(default_factory=SeverityDistribution)
    recent_activity: List[ActivityItem] = Field(default_factory=list)
