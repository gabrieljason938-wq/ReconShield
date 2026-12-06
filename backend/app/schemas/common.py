from typing import Generic, List, Optional, TypeVar
from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel

T = TypeVar("T")


class BaseSchema(BaseModel):
    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
        from_attributes=True,
    )


class FieldError(BaseSchema):
    field: str
    message: str
    code: Optional[str] = None


class ApiEnvelope(BaseSchema, Generic[T]):
    data: T
    is_mock: bool = False
    request_id: Optional[str] = None


class PaginatedEnvelope(BaseSchema, Generic[T]):
    data: List[T]
    total: int
    page: int
    page_size: int
    has_next_page: bool
    has_prev_page: bool
    is_mock: bool = False
    request_id: Optional[str] = None


class ApiErrorResponse(BaseSchema):
    message: str
    code: str
    status_code: int
    field_errors: Optional[List[FieldError]] = None
    request_id: Optional[str] = None
