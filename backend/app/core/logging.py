import contextvars
import json
import logging
import re
from datetime import datetime, timezone
from typing import Any, Dict, Optional

# Context variable to track request ID across async coroutines
request_id_ctx: contextvars.ContextVar[Optional[str]] = contextvars.ContextVar(
    "request_id", default=None
)

SENSITIVE_KEY_PATTERNS = [
    r"password",
    r"token",
    r"secret",
    r"authorization",
    r"bearer",
    r"api[_-]?key",
    r"access[_-]?token",
    r"refresh[_-]?token",
    r"cookie",
    r"hashed_password",
    r"private[_-]?key",
]

SENSITIVE_KEY_REGEX = re.compile(
    r"(" + "|".join(SENSITIVE_KEY_PATTERNS) + r")", re.IGNORECASE
)

# Regex to redact Authorization headers and Bearer tokens in text
AUTH_HEADER_REGEX = re.compile(
    r"((?:Authorization\s*:\s*)?Bearer\s+)[A-Za-z0-9\-._~+/]+=*", re.IGNORECASE
)

# Regex to redact key-value strings like password=..., "password": "..."
KEY_VAL_SECRET_PATTERNS = [
    r"password",
    r"token",
    r"secret",
    r"api[_-]?key",
    r"access[_-]?token",
    r"refresh[_-]?token",
    r"cookie",
    r"hashed_password",
    r"private[_-]?key",
]

KEY_VAL_SECRET_REGEX = re.compile(
    r'(["\']?(?:'
    + "|".join(KEY_VAL_SECRET_PATTERNS)
    + r')["\']?\s*[:=]\s*["\']?)([^"\'\s,;{}]+)(["\']?)',
    re.IGNORECASE,
)


def redact_sensitive_value(val: Any) -> Any:
    """Recursively redacts sensitive keys from dictionaries, lists, and strings."""
    if isinstance(val, dict):
        sanitized = {}
        for k, v in val.items():
            if SENSITIVE_KEY_REGEX.search(str(k)):
                sanitized[k] = "[REDACTED]"
            else:
                sanitized[k] = redact_sensitive_value(v)
        return sanitized
    elif isinstance(val, (list, tuple)):
        return [redact_sensitive_value(item) for item in val]
    elif isinstance(val, str):
        masked = AUTH_HEADER_REGEX.sub(r"\1[REDACTED]", val)
        masked = KEY_VAL_SECRET_REGEX.sub(r"\1[REDACTED]\3", masked)
        return masked
    return val


class SensitiveDataFilter(logging.Filter):
    """Logging filter that redacts passwords, tokens, API keys, and authorization secrets."""

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = redact_sensitive_value(record.msg)

        if record.args:
            if isinstance(record.args, dict):
                record.args = redact_sensitive_value(record.args)
            elif isinstance(record.args, (list, tuple)):
                record.args = tuple(redact_sensitive_value(a) for a in record.args)

        return True


class JSONLogFormatter(logging.Formatter):
    """Structured JSON formatter with ISO-8601 timestamps and request correlation IDs."""

    def format(self, record: logging.LogRecord) -> str:
        # Determine request ID from contextvar or record attributes
        req_id = request_id_ctx.get() or getattr(record, "request_id", None) or getattr(record, "requestId", None)

        log_payload: Dict[str, Any] = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }

        if req_id:
            log_payload["requestId"] = req_id

        # Attach exception details safely without client exposure
        if record.exc_info:
            exc_type, exc_val, _ = record.exc_info
            log_payload["exception"] = {
                "type": exc_type.__name__ if exc_type else "Exception",
                "message": str(exc_val) if exc_val else "",
            }

        # Include standard extra fields if present
        for key in ("user_id", "user_email", "action", "status_code", "duration_ms"):
            if hasattr(record, key):
                log_payload[key] = getattr(record, key)

        return json.dumps(log_payload)


def setup_logging(level: str = "INFO") -> None:
    """Configures structured JSON logging with security redaction filter."""
    root_logger = logging.getLogger()
    numeric_level = getattr(logging, level.upper(), logging.INFO)
    root_logger.setLevel(numeric_level)

    # Clear existing handlers to prevent duplicate lines
    for handler in list(root_logger.handlers):
        root_logger.removeHandler(handler)

    stream_handler = logging.StreamHandler()
    stream_handler.setFormatter(JSONLogFormatter())
    stream_handler.addFilter(SensitiveDataFilter())
    root_logger.addHandler(stream_handler)

    # Specifically configure the reconshield application logger
    app_logger = logging.getLogger("reconshield")
    app_logger.setLevel(numeric_level)
    app_logger.propagate = True
