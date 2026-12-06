from datetime import datetime
from typing import Any, Dict, Optional
from backend.app.schemas.common import BaseSchema


class AuditLogResponse(BaseSchema):
    id: str
    user_id: Optional[str] = None
    user_email: Optional[str] = None
    action: str
    entity_type: str
    entity_id: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None
    ip_address: Optional[str] = None
    status: Optional[str] = "success"
    created_at: datetime


class AuditLogFilterParams(BaseSchema):
    page: int = 1
    per_page: int = 20
    action: Optional[str] = None
    entity_type: Optional[str] = None
    user_id: Optional[str] = None
    status: Optional[str] = None
