from typing import Optional
from pydantic import EmailStr, Field, field_validator
from backend.app.core.security import validate_password_policy
from backend.app.schemas.common import BaseSchema
from backend.app.schemas.user import UserResponse


class LoginRequest(BaseSchema):
    email: EmailStr
    password: str = Field(..., min_length=1)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, v: EmailStr) -> str:
        return str(v).lower().strip()


class LoginResponseData(BaseSchema):
    user: UserResponse
    token: str
    csrf_token: Optional[str] = None


class LogoutResponseData(BaseSchema):
    success: bool = True


class RegisterRequest(BaseSchema):
    name: str = Field(..., min_length=2, max_length=255)
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)
    organization_name: Optional[str] = Field(default=None, max_length=255)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, v: EmailStr) -> str:
        return str(v).lower().strip()

    @field_validator("password")
    @classmethod
    def check_password_policy(cls, v: str) -> str:
        valid, err = validate_password_policy(v)
        if not valid:
            raise ValueError(err)
        return v


class ChangePasswordRequest(BaseSchema):
    current_password: str = Field(..., min_length=1)
    new_password: str = Field(..., min_length=8, max_length=128)

    @field_validator("new_password")
    @classmethod
    def check_password_policy(cls, v: str) -> str:
        valid, err = validate_password_policy(v)
        if not valid:
            raise ValueError(err)
        return v


class ChangePasswordResponseData(BaseSchema):
    success: bool = True
    message: str = "Password changed successfully."

