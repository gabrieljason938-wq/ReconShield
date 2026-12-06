from typing import Any, Optional
from pydantic import field_validator
from backend.app.schemas.assessment import ScanProfile
from backend.app.schemas.common import BaseSchema
from backend.app.schemas.report import ReportFormat


class SettingsResponse(BaseSchema):
    user_id: str
    notifications_email: bool
    notifications_browser: bool
    alert_on_critical: bool
    alert_on_high: bool
    default_scan_profile: ScanProfile
    report_format: ReportFormat
    timezone: str
    organization_name: Optional[str] = None
    api_key: Optional[str] = None

    @field_validator("user_id", mode="before")
    @classmethod
    def serialize_user_id(cls, v: Any) -> str:
        from backend.app.db.base import format_uuid
        return format_uuid(v)


class UpdateSettingsRequest(BaseSchema):
    notifications_email: Optional[bool] = None
    notifications_browser: Optional[bool] = None
    alert_on_critical: Optional[bool] = None
    alert_on_high: Optional[bool] = None
    default_scan_profile: Optional[ScanProfile] = None
    report_format: Optional[ReportFormat] = None
    timezone: Optional[str] = None
    organization_name: Optional[str] = None
    api_key: Optional[str] = None
