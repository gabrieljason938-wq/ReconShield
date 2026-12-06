from typing import Any, Dict, List
from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.api.deps import get_current_user, get_request_id, require_roles
from backend.app.core.config import settings
from backend.app.db.session import get_db
from backend.app.models.user import User
from backend.app.schemas.common import ApiEnvelope
from backend.app.services.target_verification import TargetVerificationService

router = APIRouter(prefix="/targets", tags=["Targets"])


@router.get(
    "/lab-scopes",
    response_model=ApiEnvelope[List[str]],
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(require_roles(["ADMIN", "SECURITY_ASSESSOR", "VIEWER"]))],
)
async def get_allowed_lab_scopes(
    request: Request,
    current_user: User = Depends(get_current_user),
) -> ApiEnvelope[List[str]]:
    """Retrieves server-configured allowed lab scopes for dynamic UI recognition."""
    scopes = (
        list(settings.ALLOWED_LAB_SCOPES)
        if isinstance(settings.ALLOWED_LAB_SCOPES, (list, tuple))
        else [s.strip() for s in str(settings.ALLOWED_LAB_SCOPES).split(",") if s.strip()]
    )
    return ApiEnvelope(
        data=scopes,
        is_mock=False,
        request_id=get_request_id(request),
    )


@router.post(
    "/{target_id}/verification",
    response_model=ApiEnvelope[Dict[str, Any]],
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_roles(["ADMIN", "SECURITY_ASSESSOR"]))],
)
async def create_verification_challenge(
    target_id: str,
    request: Request,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> ApiEnvelope[Dict[str, Any]]:
    """Creates or regenerates an ownership verification challenge token for the specified target."""
    target = await TargetVerificationService.create_or_refresh_challenge(session, target_id)
    data = TargetVerificationService.format_challenge_response(target)
    return ApiEnvelope(
        data=data,
        is_mock=False,
        request_id=get_request_id(request),
    )


@router.post(
    "/{target_id}/verification/check",
    response_model=ApiEnvelope[Dict[str, Any]],
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(require_roles(["ADMIN", "SECURITY_ASSESSOR"]))],
)
async def check_target_verification(
    target_id: str,
    request: Request,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> ApiEnvelope[Dict[str, Any]]:
    """
    Performs ownership verification check by inspecting DNS TXT records and HTTP well-known challenge file.
    """
    target = await TargetVerificationService.get_verification_status(session, target_id)
    await TargetVerificationService.check_ownership_verification(session, target)
    data = TargetVerificationService.format_challenge_response(target)
    return ApiEnvelope(
        data=data,
        is_mock=False,
        request_id=get_request_id(request),
    )


@router.get(
    "/{target_id}/verification",
    response_model=ApiEnvelope[Dict[str, Any]],
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(require_roles(["ADMIN", "SECURITY_ASSESSOR", "VIEWER"]))],
)
async def get_target_verification_status(
    target_id: str,
    request: Request,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> ApiEnvelope[Dict[str, Any]]:
    """Retrieves target ownership verification status, challenge token, and setup instructions."""
    target = await TargetVerificationService.get_verification_status(session, target_id)
    data = TargetVerificationService.format_challenge_response(target)
    return ApiEnvelope(
        data=data,
        is_mock=False,
        request_id=get_request_id(request),
    )
