from datetime import datetime
from typing import Any, Literal, Optional
from pydantic import EmailStr, Field, field_validator
from backend.app.db.base import format_uuid
from backend.app.schemas.common import BaseSchema

UserRole = Literal["admin", "security_assessor", "viewer", "report_consumer"]


class UserBase(BaseSchema):
    name: str
    email: EmailStr
    role: UserRole = "security_assessor"
    avatar_initials: str = Field(default="RS", max_length=4)
    organization_name: Optional[str] = None


class UserCreate(UserBase):
    password: str = Field(..., min_length=8)


class UserResponse(UserBase):
    id: str
    is_active: bool = True
    created_at: Optional[datetime] = None
    last_login_at: Optional[datetime] = None

    @field_validator("id", mode="before")
    @classmethod
    def serialize_id(cls, v: Any) -> str:
        return format_uuid(v)


class UpdateUserRoleRequest(BaseSchema):
    role: str = Field(..., min_length=3, max_length=32)

    @field_validator("role")
    @classmethod
    def validate_role(cls, v: str) -> str:
        norm = v.strip().upper()
        if norm in ("SECURITY_ASSESSOR", "SECURITY ASSESSOR"):
            norm = "ASSESSOR"
        if norm not in ("ADMIN", "ASSESSOR", "VIEWER"):
            raise ValueError(f"Invalid role: {v}. Must be ADMIN, ASSESSOR, or VIEWER.")
        return norm


class UpdateUserStatusRequest(BaseSchema):
    is_active: bool

