import json
import logging
from backend.app.core.logging import (
    JSONLogFormatter,
    SensitiveDataFilter,
    redact_sensitive_value,
    request_id_ctx,
)


def test_redact_sensitive_value_dict():
    data = {
        "user": "assessor",
        "password": "SuperSecretPassword123!",
        "token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.dummy",
        "api_key": "rs_live_abcdef123456",
        "nested": {
            "secret": "db_pass",
            "normal": "safe_value",
        },
    }
    redacted = redact_sensitive_value(data)
    assert redacted["password"] == "[REDACTED]"
    assert redacted["token"] == "[REDACTED]"
    assert redacted["api_key"] == "[REDACTED]"
    assert redacted["nested"]["secret"] == "[REDACTED]"
    assert redacted["nested"]["normal"] == "safe_value"
    assert redacted["user"] == "assessor"


def test_redact_sensitive_value_string():
    raw_str = "Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.dummy with password=SecretPassword123!"
    redacted = redact_sensitive_value(raw_str)
    assert "Bearer [REDACTED]" in redacted
    assert "SecretPassword123!" not in redacted


def test_sensitive_data_filter_on_log_record():
    record = logging.LogRecord(
        name="test_logger",
        level=logging.INFO,
        pathname="test.py",
        lineno=10,
        msg="User login attempt with password=MySecretPass",
        args=(),
        exc_info=None,
    )
    filter_ = SensitiveDataFilter()
    filter_.filter(record)
    assert "MySecretPass" not in record.msg
    assert "[REDACTED]" in record.msg


def test_json_log_formatter_output():
    token = request_id_ctx.set("req_test_12345")
    try:
        record = logging.LogRecord(
            name="reconshield.test",
            level=logging.WARNING,
            pathname="test.py",
            lineno=25,
            msg="Target assessment out of scope",
            args=(),
            exc_info=None,
        )
        formatter = JSONLogFormatter()
        formatted = formatter.format(record)
        parsed = json.loads(formatted)

        assert parsed["level"] == "WARNING"
        assert parsed["logger"] == "reconshield.test"
        assert parsed["message"] == "Target assessment out of scope"
        assert parsed["requestId"] == "req_test_12345"
        assert "timestamp" in parsed
    finally:
        request_id_ctx.reset(token)
