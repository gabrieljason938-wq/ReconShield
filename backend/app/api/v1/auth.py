from fastapi import APIRouter, Depends, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession
from backend.app.api.deps import get_client_ip, get_current_user, get_request_id, get_user_agent
from backend.app.core.config import settings
from backend.app.core.rate_limit import RateLimit
from backend.app.db.session import get_db
from backend.app.models.user import User
from backend.app.schemas.auth import (
    ChangePasswordRequest,
    ChangePasswordResponseData,
    LoginRequest,
    LoginResponseData,
    LogoutResponseData,
    RegisterRequest,
)
from backend.app.schemas.common import ApiEnvelope
from backend.app.schemas.user import UserResponse
from backend.app.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["Authentication"])

is_dev = settings.APP_ENV.lower() in ("development", "dev", "test", "testing")


@router.post(
    "/register",
    response_model=ApiEnvelope[UserResponse],
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(RateLimit("register", default_limit=settings.RATE_LIMIT_REGISTER_PER_MINUTE))],
)
async def register(
    payload: RegisterRequest,
    request: Request,
    session: AsyncSession = Depends(get_db),
) -> ApiEnvelope[UserResponse]:
    """
    Registers a new tenant user account.
    By default, new registrations are assigned the read-only VIEWER role.
    Only administrators can promote users to ASSESSOR or ADMIN.
    """
    ip_address = get_client_ip(request)
    user_agent = get_user_agent(request)

    user = await AuthService.register(
        session=session,
        register_data=payload,
        ip_address=ip_address,
        user_agent=user_agent,
    )

    return ApiEnvelope(
        data=UserResponse.model_validate(user),
        is_mock=False,
        request_id=get_request_id(request),
    )


@router.post(
    "/login",
    response_model=ApiEnvelope[LoginResponseData],
    dependencies=[Depends(RateLimit("login", default_limit=settings.RATE_LIMIT_LOGIN_PER_MINUTE))],
)
async def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    session: AsyncSession = Depends(get_db),
) -> ApiEnvelope[LoginResponseData]:
    """
    Exchanges email and password credentials for an Argon2id-verified JWT session token.
    Delivers JWT in both JSON body and an httpOnly, SameSite=Lax cookie alongside a CSRF token.
    """
    ip_address = get_client_ip(request)
    user_agent = get_user_agent(request)

    user, token, csrf_token = await AuthService.authenticate(
        session=session,
        login_data=payload,
        ip_address=ip_address,
        user_agent=user_agent,
    )

    # Deliver short-lived JWT in httpOnly, SameSite=Lax cookie
    cookie_max_age = settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60
    response.set_cookie(
        key="access_token",
        value=token,
        max_age=cookie_max_age,
        httponly=True,
        secure=not is_dev,
        samesite="lax",
        path="/",
    )

    # Deliver CSRF token in client-readable cookie for double-submit header verification
    response.set_cookie(
        key="csrf_token",
        value=csrf_token,
        max_age=cookie_max_age,
        httponly=False,
        secure=not is_dev,
        samesite="lax",
        path="/",
    )

    user_resp = UserResponse.model_validate(user)
    return ApiEnvelope(
        data=LoginResponseData(user=user_resp, token=token, csrf_token=csrf_token),
        is_mock=False,
        request_id=get_request_id(request),
    )


@router.post("/logout", response_model=ApiEnvelope[LogoutResponseData])
async def logout(
    request: Request,
    response: Response,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> ApiEnvelope[LogoutResponseData]:
    """
    Invalidates user session by recording token jti in revoked_tokens,
    clearing session cookies, and logging an audit event.
    """
    ip_address = get_client_ip(request)
    user_agent = get_user_agent(request)

    payload = getattr(request.state, "token_payload", {}) or {}
    token_jti = payload.get("jti")
    token_exp = payload.get("exp")

    await AuthService.logout(
        session=session,
        user=current_user,
        token_jti=token_jti,
        token_exp=token_exp,
        ip_address=ip_address,
        user_agent=user_agent,
    )

    response.delete_cookie(key="access_token", path="/", samesite="lax")
    response.delete_cookie(key="csrf_token", path="/", samesite="lax")

    return ApiEnvelope(
        data=LogoutResponseData(success=True),
        is_mock=False,
        request_id=get_request_id(request),
    )


@router.get("/me", response_model=ApiEnvelope[UserResponse])
async def get_me(
    request: Request,
    current_user: User = Depends(get_current_user),
) -> ApiEnvelope[UserResponse]:
    """Returns the authenticated user's profile and permissions."""
    return ApiEnvelope(
        data=UserResponse.model_validate(current_user),
        is_mock=False,
        request_id=get_request_id(request),
    )


@router.post(
    "/change-password",
    response_model=ApiEnvelope[ChangePasswordResponseData],
    dependencies=[Depends(RateLimit("password_change", default_limit=settings.RATE_LIMIT_PASSWORD_CHANGE_PER_MINUTE))],
)
async def change_password(
    payload: ChangePasswordRequest,
    request: Request,
    response: Response,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> ApiEnvelope[ChangePasswordResponseData]:
    """
    Updates the caller's password after verifying current credentials and enforcing password policy.
    Revokes the current session token to require re-authentication.
    """
    ip_address = get_client_ip(request)
    user_agent = get_user_agent(request)

    token_payload = getattr(request.state, "token_payload", {}) or {}
    token_jti = token_payload.get("jti")
    token_exp = token_payload.get("exp")

    await AuthService.change_password(
        session=session,
        user=current_user,
        data=payload,
        token_jti=token_jti,
        token_exp=token_exp,
        ip_address=ip_address,
        user_agent=user_agent,
    )

    response.delete_cookie(key="access_token", path="/", samesite="lax")
    response.delete_cookie(key="csrf_token", path="/", samesite="lax")

    return ApiEnvelope(
        data=ChangePasswordResponseData(
            success=True,
            message="Password changed successfully. Please sign in with your new password.",
        ),
        is_mock=False,
        request_id=get_request_id(request),
    )

