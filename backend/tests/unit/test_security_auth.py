import uuid
from datetime import timedelta
import pytest
from backend.app.core.exceptions import UnauthorizedException
from backend.app.core.security import (
    create_access_token,
    decode_access_token,
    generate_csrf_token,
    hash_password,
    validate_password_policy,
    verify_csrf_token,
    verify_dummy_password,
    verify_password,
)


def test_argon2id_hashing_and_verification():
    password = "SuperSecretPassword123!"
    hashed = hash_password(password)

    # Starts with standard argon2id prefix
    assert hashed.startswith("$argon2id$")
    assert verify_password(password, hashed) is True
    assert verify_password("WrongPassword123!", hashed) is False
    assert verify_password("", hashed) is False


def test_dummy_password_verification():
    # Calling verify_dummy_password always returns False, but takes genuine Argon2id time
    result = verify_dummy_password("SomeAttemptedPassword123!")
    assert result is False


def test_password_policy_validation():
    # Valid passwords
    valid, err = validate_password_policy("StrongPassword123!")
    assert valid is True
    assert err is None

    valid, err = validate_password_policy("ValidPassw0rd#$")
    assert valid is True

    # Invalid: Too short (<8)
    valid, err = validate_password_policy("Short1!")
    assert valid is False
    assert "at least 8" in err

    # Invalid: No uppercase
    valid, err = validate_password_policy("lowercase123!")
    assert valid is False
    assert "uppercase" in err

    # Invalid: No lowercase
    valid, err = validate_password_policy("UPPERCASE123!")
    assert valid is False
    assert "lowercase" in err

    # Invalid: No digits or special characters
    valid, err = validate_password_policy("OnlyLettersPassword")
    assert valid is False
    assert "number or special" in err

    # Invalid: Leading or trailing whitespace
    valid, err = validate_password_policy(" ValidPassword123! ")
    assert valid is False
    assert "whitespace" in err


def test_jwt_token_creation_claims_and_decoding():
    user_id = str(uuid.uuid4())
    jti = uuid.uuid4().hex
    token = create_access_token(
        subject=user_id,
        role="admin",
        email="admin@reconshield.io",
        name="System Administrator",
        jti=jti,
    )

    payload = decode_access_token(token)
    assert payload["sub"] == user_id
    assert payload["role"] == "admin"
    assert payload["email"] == "admin@reconshield.io"
    assert payload["name"] == "System Administrator"
    assert payload["jti"] == jti
    assert "iat" in payload
    assert "exp" in payload
    assert payload["exp"] > payload["iat"]


def test_jwt_token_expiration_rejection():
    # Token expired 10 minutes ago
    expired_token = create_access_token(
        subject="expired-user",
        role="viewer",
        email="expired@test.io",
        name="Expired User",
        expires_delta=timedelta(minutes=-10),
    )

    with pytest.raises(UnauthorizedException) as exc_info:
        decode_access_token(expired_token)
    assert "expired" in str(exc_info.value.message).lower()


def test_jwt_token_tampering_rejection():
    token = create_access_token(
        subject="tamper-user",
        role="viewer",
        email="tamper@test.io",
        name="Tamper User",
    )
    tampered_token = token[:-5] + "XXXXX"

    with pytest.raises(UnauthorizedException) as exc_info:
        decode_access_token(tampered_token)
    assert "invalid" in str(exc_info.value.message).lower()


def test_csrf_token_generation_and_verification():
    csrf1 = generate_csrf_token()
    csrf2 = generate_csrf_token()

    assert len(csrf1) >= 32
    assert csrf1 != csrf2

    # Matching tokens
    assert verify_csrf_token(csrf1, csrf1) is True

    # Mismatched tokens
    assert verify_csrf_token(csrf1, csrf2) is False

    # Missing or empty tokens
    assert verify_csrf_token(None, csrf1) is False
    assert verify_csrf_token(csrf1, None) is False
    assert verify_csrf_token("", csrf1) is False


@pytest.mark.asyncio
async def test_bootstrap_admin_command(setup_test_db):
    from backend.app.commands.bootstrap_admin import bootstrap_admin
    from backend.app.db.session import AsyncSessionLocal
    from backend.app.repositories.user_repository import UserRepository

    # Run bootstrap for brand-new admin
    await bootstrap_admin(
        email="new.bootstrap.admin@reconshield.io",
        password="BootstrappedPass123!",
        name="Bootstrapped Admin",
    )

    async with AsyncSessionLocal() as session:
        user = await UserRepository.get_by_email(session, "new.bootstrap.admin@reconshield.io")
        assert user is not None
        assert user.role == "admin"
        assert user.is_active is True
        assert verify_password("BootstrappedPass123!", user.hashed_password) is True

    # Re-running bootstrap promotes / updates password idempotently
    await bootstrap_admin(
        email="new.bootstrap.admin@reconshield.io",
        password="UpdatedBootstrappedPass123!",
        name="Bootstrapped Admin Renamed",
    )

    async with AsyncSessionLocal() as session:
        user2 = await UserRepository.get_by_email(session, "new.bootstrap.admin@reconshield.io")
        assert user2 is not None
        assert user2.full_name == "Bootstrapped Admin Renamed"
        assert verify_password("UpdatedBootstrappedPass123!", user2.hashed_password) is True
