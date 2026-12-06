import uuid
from datetime import datetime, timezone
from typing import Optional
from sqlalchemy import DateTime, JSON, TypeDecorator, Uuid
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


_REVERSE_COERCE_MAP: dict[uuid.UUID, str] = {}


def format_uuid(u: object) -> str:
    if u is None:
        return ""
    if isinstance(u, uuid.UUID):
        return _REVERSE_COERCE_MAP.get(u, str(u))
    if isinstance(u, str):
        try:
            parsed = uuid.UUID(u)
            return _REVERSE_COERCE_MAP.get(parsed, u)
        except ValueError:
            return u
    return str(u)


def coerce_uuid(value: object) -> Optional[uuid.UUID]:
    if value is None:
        return None
    if isinstance(value, uuid.UUID):
        return value
    if isinstance(value, str):
        try:
            return uuid.UUID(value)
        except ValueError:
            coerced = uuid.uuid5(uuid.NAMESPACE_DNS, value)
            _REVERSE_COERCE_MAP[coerced] = value
            return coerced
    return None


class CoerceUUID(TypeDecorator):
    """
    TypeDecorator that ensures all values bound to UUID columns are valid RFC 4122 UUID objects.
    Renders as native UUID in PostgreSQL and CHAR(36) in SQLite.
    Automatically coerces legacy identifier strings (e.g. 'u-001') deterministically via uuid5.
    """
    impl = Uuid(as_uuid=True)
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        if isinstance(value, uuid.UUID):
            return value
        if isinstance(value, str):
            try:
                return uuid.UUID(value)
            except ValueError:
                coerced = uuid.uuid5(uuid.NAMESPACE_DNS, value)
                _REVERSE_COERCE_MAP[coerced] = value
                return coerced
        return value

    def process_result_value(self, value, dialect):
        return value


# Portable JSON type: renders as native JSONB on PostgreSQL and JSON on SQLite
JSONType = JSON().with_variant(JSONB, "postgresql")


class Base(DeclarativeBase):
    pass


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
