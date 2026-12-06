import secrets
import pytest
from pydantic_core import ValidationError
from backend.app.core.config import Settings


def test_settings_valid_dev_configuration():
    s = Settings(
        APP_ENV="development",
        JWT_SECRET_KEY="dev_super_secret_signing_key_for_testing",
    )
    assert s.APP_ENV == "development"
    assert s.ENVIRONMENT == "development"
    assert s.JWT_SECRET_KEY == "dev_super_secret_signing_key_for_testing"
    assert s.SECRET_KEY == "dev_super_secret_signing_key_for_testing"
    assert s.DEBUG is True


def test_settings_refuses_weak_key_in_production():
    with pytest.raises(ValidationError) as exc_info:
        Settings(
            APP_ENV="production",
            JWT_SECRET_KEY="too_short",
        )
    assert "JWT_SECRET_KEY must be at least 32 characters in production environment" in str(exc_info.value)


def test_settings_refuses_placeholder_key_in_production():
    for bad_key in [
        "this_is_a_32_char_long_secret_key_with_password",
        "<CHANGE_ME_GENERATE_MIN_32_RANDOM_CHARS>",
    ]:
        with pytest.raises(ValidationError) as exc_info:
            Settings(
                APP_ENV="production",
                JWT_SECRET_KEY=bad_key,
            )
        assert "contains weak/insecure placeholder text" in str(exc_info.value)


def test_settings_accepts_strong_key_in_production():
    strong_key = secrets.token_hex(32)
    s = Settings(
        APP_ENV="production",
        JWT_SECRET_KEY=strong_key,
    )
    assert s.APP_ENV == "production"
    assert s.JWT_SECRET_KEY == strong_key
    assert s.DEBUG is False
