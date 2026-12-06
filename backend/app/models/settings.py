from dataclasses import dataclass
from typing import Optional


@dataclass
class UserSettings:
    id: str
    user_id: str
    notifications_email: bool = True
    notifications_browser: bool = True
    alert_on_critical: bool = True
    alert_on_high: bool = True
    default_scan_profile: str = "standard"
    report_format: str = "pdf"
    timezone: str = "UTC"
    organization_name: Optional[str] = None
    api_key: Optional[str] = None
