from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession
from backend.app.api.deps import get_client_ip, get_current_user, get_request_id, get_user_agent
from backend.app.db.base import format_uuid
from backend.app.db.session import get_db
from backend.app.models.user import User
from backend.app.schemas.common import ApiEnvelope
from backend.app.schemas.settings import SettingsResponse, UpdateSettingsRequest
from backend.app.services.settings_service import SettingsService

router = APIRouter(prefix="/settings", tags=["Settings"])


def _serialize_settings(s) -> SettingsResponse:
    return SettingsResponse(
        user_id=format_uuid(s.user_id),
        notifications_email=s.notifications_email,
        notifications_browser=s.notifications_browser,
        alert_on_critical=s.alert_on_critical,
        alert_on_high=s.alert_on_high,
        default_scan_profile=s.default_scan_profile,
        report_format=s.report_format,
        timezone=s.timezone,
        organization_name=s.organization_name,
        api_key=s.api_key,
    )


@router.get("", response_model=ApiEnvelope[SettingsResponse])
async def get_settings(
    request: Request,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> ApiEnvelope[SettingsResponse]:
    """Retrieves authenticated assessor and tenant settings."""
    settings = await SettingsService.get_settings(session, current_user.id)
    return ApiEnvelope(
        data=_serialize_settings(settings),
        is_mock=False,
        request_id=get_request_id(request),
    )


@router.patch("", response_model=ApiEnvelope[SettingsResponse])
async def update_settings(
    payload: UpdateSettingsRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> ApiEnvelope[SettingsResponse]:
    """Updates assessor preferences, alert parameters, and default profiles."""
    ip_address = get_client_ip(request)
    user_agent = get_user_agent(request)

    updated = await SettingsService.update_settings(
        session=session,
        user=current_user,
        data=payload,
        ip_address=ip_address,
        user_agent=user_agent,
    )

    return ApiEnvelope(
        data=_serialize_settings(updated),
        is_mock=False,
        request_id=get_request_id(request),
    )
