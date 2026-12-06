import re
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional, Tuple
import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError, VerificationError, InvalidHashError

from backend.app.core.config import settings
from backend.app.core.exceptions import UnauthorizedException
from backend.app.db.base import format_uuid

# Argon2id password hasher with secure parameters
ph = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # 64 MB
    parallelism=4,
    hash_len=32,
    salt_len=16,
)

# Pre-computed dummy Argon2id hash for constant-time comparison against nonexistent users
DUMMY_ARGON2_HASH: str = ph.hash("ReconShieldDummyAuthConstantTimeSalt2026!")


def hash_password(password: str) -> str:
    """Hashes a plaintext password using Argon2id."""
    return ph.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verifies a plaintext password against an Argon2id hash."""
    try:
        return ph.verify(hashed_password, plain_password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def verify_dummy_password(plain_password: str) -> bool:
    """Performs a dummy Argon2id verification to equalize timing when user does not exist."""
    return verify_password(plain_password, DUMMY_ARGON2_HASH)


def validate_password_policy(password: str) -> Tuple[bool, Optional[str]]:
    """
    Enforces password complexity policy:
    - Length between 8 and 128 characters
    - At least one uppercase letter
    - At least one lowercase letter
    - At least one number or special character
    - Cannot contain only whitespace
    """
    if not password or len(password) < 8:
        return False, "Password must be at least 8 characters long."
    if len(password) > 128:
        return False, "Password cannot exceed 128 characters."
    if not re.search(r"[A-Z]", password):
        return False, "Password must contain at least one uppercase letter."
    if not re.search(r"[a-z]", password):
        return False, "Password must contain at least one lowercase letter."
    if not re.search(r"[0-9\W_]", password):
        return False, "Password must contain at least one number or special character."
    if password.strip() != password:
        return False, "Password cannot begin or end with whitespace."
    return True, None


def generate_csrf_token() -> str:
    """Generates a cryptographically strong random token for double-submit CSRF defense."""
    return secrets.token_urlsafe(32)


def verify_csrf_token(header_token: Optional[str], cookie_token: Optional[str]) -> bool:
    """Validates double-submit CSRF token using constant-time comparison."""
    if not header_token or not cookie_token:
        return False
    return secrets.compare_digest(header_token.strip(), cookie_token.strip())


def create_access_token(
    subject: str,
    role: str,
    email: str,
    name: str,
    expires_delta: Optional[timedelta] = None,
    jti: Optional[str] = None,
) -> str:
    """Creates a cryptographically signed JWT bearer token with jti, sub, and role claims."""
    now = datetime.now(timezone.utc)
    if expires_delta:
        expire = now + expires_delta
    else:
        expire = now + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)

    token_jti = jti or uuid.uuid4().hex

    payload: Dict[str, Any] = {
        "sub": format_uuid(subject),
        "role": role,
        "email": email,
        "name": name,
        "jti": token_jti,
        "iat": int(now.timestamp()),
        "exp": int(expire.timestamp()),
    }
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def decode_access_token(token: str) -> Dict[str, Any]:
    """Decodes and validates a JWT bearer token signature and expiration."""
    try:
        payload = jwt.decode(
            token,
            settings.SECRET_KEY,
            algorithms=[settings.ALGORITHM],
            options={"require": ["sub", "exp", "iat"]},
        )
        return payload
    except jwt.ExpiredSignatureError as err:
        raise UnauthorizedException("Session has expired. Please sign in again.") from err
    except jwt.PyJWTError as err:
        raise UnauthorizedException("Invalid authentication token.") from err

