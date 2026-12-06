from typing import Callable, List, Optional, Sequence, Union
from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession
from backend.app.core.exceptions import ForbiddenException, UnauthorizedException
from backend.app.core.security import decode_access_token
from backend.app.db.session import get_db
from backend.app.models.user import User
from backend.app.repositories.user_repository import UserRepository

security = HTTPBearer(auto_error=False)


def normalize_role(role_name: str) -> str:
    norm = role_name.lower().strip()
    if norm in ("assessor", "security_assessor", "security assessor"):
        return "security_assessor"
    return norm


async def get_current_user(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
    session: AsyncSession = Depends(get_db),
) -> User:
    """
    Dependency to retrieve and authenticate the current user from Bearer JWT or httpOnly cookie.
    Enforces expiration validation, token revocation verification, inactive account checks,
    and double-submit CSRF protection on state-changing requests when authenticated via cookie.
    """
    token: Optional[str] = None
    is_cookie_auth = False

    # 1. Check Authorization Bearer header first
    if credentials and credentials.credentials:
        token = credentials.credentials
    elif "authorization" in request.headers:
        auth_header = request.headers["authorization"].strip()
        if auth_header.lower().startswith("bearer "):
            token = auth_header[7:].strip()

    # 2. Check httpOnly access_token cookie
    if not token and "access_token" in request.cookies:
        token = request.cookies.get("access_token")
        is_cookie_auth = True

    if not token:
        raise UnauthorizedException("Authentication token is missing.")

    # 3. Enforce Double-Submit CSRF check on cookie-authenticated mutating requests
    if is_cookie_auth and request.method.upper() in ("POST", "PUT", "PATCH", "DELETE"):
        csrf_cookie = request.cookies.get("csrf_token")
        csrf_header = request.headers.get("X-CSRF-Token") or request.headers.get("x-csrf-token")
        from backend.app.core.security import verify_csrf_token

        if not verify_csrf_token(csrf_header, csrf_cookie):
            raise ForbiddenException("CSRF token verification failed on cookie-authenticated request.")

    # 4. Cryptographic signature and expiration check
    payload = decode_access_token(token)

    # 5. Token Revocation check
    jti = payload.get("jti")
    if jti:
        from backend.app.repositories.revoked_token_repository import RevokedTokenRepository

        if await RevokedTokenRepository.is_token_revoked(session, jti):
            raise UnauthorizedException("Token has been revoked. Please sign in again.")

    # 6. User lookup
    user_id = payload.get("sub")
    if not user_id:
        raise UnauthorizedException("Invalid token payload.")

    user = await UserRepository.get_by_id(session, user_id)
    if not user:
        raise UnauthorizedException("User associated with token not found.")

    if not user.is_active:
        raise UnauthorizedException("User account is inactive.")

    # Store authenticated user and token metadata in request state
    request.state.user = user
    request.state.token = token
    request.state.token_payload = payload
    return user


def require_roles(*allowed_roles: Union[str, Sequence[str]]) -> Callable:
    """Enforces role-based server-side authorization. Accepts ADMIN, ASSESSOR, VIEWER or normalized variants."""
    flat_roles: List[str] = []
    for r in allowed_roles:
        if isinstance(r, str):
            flat_roles.append(r)
        else:
            flat_roles.extend(r)
    normalized_allowed = {normalize_role(r) for r in flat_roles}

    async def role_checker(current_user: User = Depends(get_current_user)) -> User:
        user_norm_role = normalize_role(current_user.role)
        if user_norm_role not in normalized_allowed:
            raise ForbiddenException(
                f"Action forbidden. Required roles: {', '.join(str(r) for r in flat_roles)}. Your role: {current_user.role}"
            )
        return current_user

    return role_checker


require_role = require_roles



def get_client_ip(request: Request) -> str:
    """Extracts client IP address safely, checking proxy headers."""
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "127.0.0.1"


def get_user_agent(request: Request) -> str:
    """Extracts User-Agent string from request headers."""
    return request.headers.get("user-agent", "Unknown")


def get_request_id(request: Request) -> str:
    """Returns the current request ID from request state."""
    return str(getattr(request.state, "request_id", "") or "")

