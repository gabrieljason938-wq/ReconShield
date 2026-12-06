from datetime import datetime
from typing import Any, List, Literal, Optional
from pydantic import Field, field_validator
from backend.app.schemas.common import BaseSchema

AssetType = Literal[
    "domain",
    "subdomain",
    "ip",
    "api_endpoint",
    "url",
    "cloud_resource",
]
AssetScope = Literal["in_scope", "requires_authorization"]
AssetStatus = Literal["active", "inactive", "unknown"]


class ServiceResponse(BaseSchema):
    id: str
    name: str
    port: int
    protocol: str = "tcp"
    version: Optional[str] = None
    banner: Optional[str] = None

    @field_validator("id", mode="before")
    @classmethod
    def serialize_id(cls, v: Any) -> str:
        from backend.app.db.base import format_uuid
        return format_uuid(v)


class AssetResponse(BaseSchema):
    id: str
    hostname: str
    ip: Optional[str] = None
    type: AssetType
    service: Optional[str] = None
    version: Optional[str] = None
    findings_count: int = 0
    last_assessed_at: Optional[datetime] = None
    status: AssetStatus
    scope: AssetScope
    ports: Optional[List[int]] = Field(default_factory=list)
    technologies: Optional[List[str]] = Field(default_factory=list)
    services: Optional[List[ServiceResponse]] = Field(default_factory=list)
    risk_score: Optional[int] = Field(default=None, ge=0, le=100)
    asn: Optional[str] = None
    reverse_dns: Optional[str] = None
    first_discovered_at: Optional[str] = None
    scope_token: Optional[str] = None

    @field_validator("id", mode="before")
    @classmethod
    def serialize_id(cls, v: Any) -> str:
        from backend.app.db.base import format_uuid
        return format_uuid(v)

    @field_validator("type", mode="before")
    @classmethod
    def normalize_type(cls, v: Any) -> str:
        if isinstance(v, str):
            val = v.lower()
            if val == "host":
                return "ip"
            return val
        return v
