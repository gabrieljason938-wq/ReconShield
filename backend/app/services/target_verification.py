from datetime import datetime, timedelta, timezone
import logging
import secrets
from typing import Any, Callable, Dict, List, Optional, Tuple
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.config import settings
from backend.app.core.exceptions import NotFoundException
from backend.app.db.base import format_uuid
from backend.app.engine.net import AuditedNetworkClient
from backend.app.models.assessment import Assessment
from backend.app.models.assessment_scope import AssessmentScope
from backend.app.models.assessment_target import AssessmentTarget
from backend.app.models.user import User
from backend.app.services.audit_service import AuditService
from backend.app.services.dns_collector import default_dns_query
from backend.app.services.target_validation import matches_lab_scope

logger = logging.getLogger("reconshield.target_verification")

TXTResolverType = Callable[[str], List[str]]


def default_txt_resolver(qname: str) -> List[str]:
    """Queries DNS TXT records for ownership verification challenge."""
    return default_dns_query(qname, "TXT")


def ensure_utc(dt: Optional[datetime]) -> Optional[datetime]:
    """Ensures datetime is timezone-aware UTC for cross-database (PostgreSQL/SQLite) parity."""
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def generate_verification_token() -> str:
    """Generates a cryptographically random, collision-resistant verification token."""
    return f"rs-verify-{secrets.token_hex(16)}"


class TargetVerificationService:
    @staticmethod
    def format_challenge_response(target: AssessmentTarget) -> Dict[str, Any]:
        """Formats user-facing verification challenge and instruction payload."""
        token = target.verification_token or ""
        hostname = target.hostname
        port = target.port
        scheme = target.protocol or "https"
        port_suffix = f":{port}" if (scheme == "https" and port != 443) or (scheme == "http" and port != 80) else ""

        dns_record = f"_reconshield-verify.{hostname}"
        http_url = f"{scheme}://{hostname}{port_suffix}/.well-known/reconshield-verification.txt"

        return {
            "targetId": format_uuid(target.id),
            "hostname": hostname,
            "token": token,
            "status": target.verification_status,
            "method": target.verification_method,
            "dnsRecord": dns_record,
            "dnsRecordType": "TXT",
            "dnsExpectedValue": token,
            "httpUrl": http_url,
            "httpExpectedContent": token,
            "verifiedAt": target.verified_at,
            "expiresAt": target.verification_expires_at,
            "checkedAt": target.verification_checked_at,
            "error": target.verification_error,
        }

    @staticmethod
    async def create_or_refresh_challenge(
        session: AsyncSession,
        target_id: str,
    ) -> AssessmentTarget:
        """
        Creates or refreshes an ownership verification challenge token for the given target.
        """
        target = await session.get(AssessmentTarget, target_id)
        if not target:
            raise NotFoundException("AssessmentTarget", target_id)

        now = datetime.now(timezone.utc)
        token = generate_verification_token()
        ttl_days = getattr(settings, "TARGET_VERIFICATION_TOKEN_TTL_DAYS", 30)

        target.verification_token = token
        target.verification_status = "UNVERIFIED"
        target.verification_method = None
        target.verified_at = None
        target.verification_expires_at = now + timedelta(days=ttl_days)
        target.verification_error = None
        target.verification_checked_at = None

        await session.flush()
        return target

    @staticmethod
    async def get_verification_status(
        session: AsyncSession,
        target_id: str,
    ) -> AssessmentTarget:
        """Retrieves the target record along with its current verification status."""
        target = await session.get(AssessmentTarget, target_id)
        if not target:
            raise NotFoundException("AssessmentTarget", target_id)

        # Check for token expiration
        now = datetime.now(timezone.utc)
        expires_at = ensure_utc(target.verification_expires_at)
        if expires_at and expires_at < now:
            if target.verification_status != "EXPIRED":
                target.verification_status = "EXPIRED"
                target.verification_error = "Verification token has expired."
                await session.flush()

        return target

    @staticmethod
    async def check_ownership_verification(
        session: AsyncSession,
        target: AssessmentTarget,
        txt_resolver: Optional[TXTResolverType] = None,
        network_client: Optional[AuditedNetworkClient] = None,
    ) -> Tuple[bool, str]:
        """
        Executes the ownership verification check:
        1. Lab Scope configured by an administrator: automatically verified.
        2. DNS TXT record check (_reconshield-verify.<host> == token).
        3. HTTP well-known file check (/.well-known/reconshield-verification.txt == token).
        """
        now = datetime.now(timezone.utc)
        target.verification_checked_at = now

        # 0. Expiry check
        expires_at = ensure_utc(target.verification_expires_at)
        if expires_at and expires_at < now:
            target.verification_status = "EXPIRED"
            target.verification_error = "Verification token has expired. Please create a new challenge."
            await session.commit()
            return False, target.verification_error

        hostname = target.hostname
        clean_host = hostname.strip().rstrip(".")

        # Collect legitimate candidate verification tokens for this target
        candidate_tokens: List[str] = []
        if target.verification_token and target.verification_token.strip():
            candidate_tokens.append(target.verification_token.strip())
        if target.scope_definition and target.scope_definition.strip().startswith("rs-verify-"):
            tok = target.scope_definition.strip()
            if tok not in candidate_tokens:
                candidate_tokens.append(tok)

        # Also retrieve scope tokens from matching verified AssessmentScope records
        stmt = select(AssessmentScope).where(AssessmentScope.verification_status == "VERIFIED")
        scopes_res = await session.execute(stmt)
        all_scopes = scopes_res.scalars().all()
        for scp in all_scopes:
            if scp.matches(clean_host) and scp.scope_token and scp.scope_token.strip().startswith("rs-verify-"):
                tok = scp.scope_token.strip()
                if tok not in candidate_tokens:
                    candidate_tokens.append(tok)

        if not candidate_tokens:
            token = generate_verification_token()
            target.verification_token = token
            ttl_days = getattr(settings, "TARGET_VERIFICATION_TOKEN_TTL_DAYS", 30)
            target.verification_expires_at = now + timedelta(days=ttl_days)
            target.verification_status = "UNVERIFIED"
            await session.commit()
            candidate_tokens.append(token)
        else:
            token = candidate_tokens[0]

        # Check creator role
        assessment = None
        if target.assessment_id:
            assessment = await session.get(Assessment, target.assessment_id)

        is_non_admin_assessor = False
        if assessment and assessment.created_by:
            creator = await session.get(User, assessment.created_by)
            if creator and (creator.role or "").lower() in ("assessor", "security_assessor", "viewer") and not getattr(creator, "is_admin", False):
                is_non_admin_assessor = True

        # 1. Lab Scope Exception (Only verified if configured by an ADMIN or server ALLOWED_LAB_SCOPES)
        lab_scopes = settings.ALLOWED_LAB_SCOPES
        if lab_scopes and matches_lab_scope(clean_host, None, lab_scopes):
            if not is_non_admin_assessor or target.verification_method == "LAB_SCOPE":
                target.verification_status = "VERIFIED"
                target.verification_method = "LAB_SCOPE"
                target.verified_at = target.verified_at or now
                target.verification_error = None
                await session.commit()
                logger.info(f"Target '{hostname}' verified via configured administrative laboratory scope.")
                await AuditService.log_event(
                    session=session,
                    action="TARGET_VERIFICATION_ATTEMPT",
                    resource_type="Target",
                    resource_id=str(target.id),
                    status="success",
                    details={"hostname": clean_host, "method": "LAB_SCOPE", "status": "VERIFIED"},
                )
                return True, "Verified via administrative laboratory scope configuration."

        # 2. DNS TXT Record Verification
        dns_query = txt_resolver or default_txt_resolver
        dns_qname = f"_reconshield-verify.{clean_host}"
        try:
            txt_records = dns_query(dns_qname)
            for txt_val in txt_records:
                for cand in candidate_tokens:
                    if cand in txt_val:
                        target.verification_token = cand
                        target.verification_status = "VERIFIED"
                        target.verification_method = "DNS_TXT"
                        target.verified_at = now
                        target.verification_error = None
                        await session.commit()
                        logger.info(f"Target '{hostname}' successfully verified via DNS TXT record at '{dns_qname}'.")
                        await AuditService.log_event(
                            session=session,
                            action="TARGET_VERIFICATION_ATTEMPT",
                            resource_type="Target",
                            resource_id=str(target.id),
                            status="success",
                            details={"hostname": clean_host, "method": "DNS_TXT", "status": "VERIFIED", "token": cand},
                        )
                        return True, f"Verified via DNS TXT record at {dns_qname}"
        except Exception as e:
            logger.debug(f"DNS TXT verification lookup error for {dns_qname}: {e}")

        # 3. HTTP /.well-known/reconshield-verification.txt Verification (via AuditedNetworkClient)
        scheme = target.protocol or "https"
        port = target.port
        port_suffix = f":{port}" if (scheme == "https" and port != 443) or (scheme == "http" and port != 80) else ""
        well_known_url = f"{scheme}://{clean_host}{port_suffix}/.well-known/reconshield-verification.txt"

        client = network_client or AuditedNetworkClient(
            allowed_lab_scopes=settings.ALLOWED_LAB_SCOPES,
            verify_ssl=False,  # Allow verification even if certificate is self-signed/testing
        )

        try:
            resp = await client.get(well_known_url, timeout=5.0)
            if resp.status_code == 200:
                for cand in candidate_tokens:
                    if cand in resp.text:
                        target.verification_token = cand
                        target.verification_status = "VERIFIED"
                        target.verification_method = "HTTP_WELL_KNOWN"
                        target.verified_at = now
                        target.verification_error = None
                        await session.commit()
                        logger.info(f"Target '{hostname}' successfully verified via HTTP file at '{well_known_url}'.")
                        await AuditService.log_event(
                            session=session,
                            action="TARGET_VERIFICATION_ATTEMPT",
                            resource_type="Target",
                            resource_id=str(target.id),
                            status="success",
                            details={"hostname": clean_host, "method": "HTTP_WELL_KNOWN", "status": "VERIFIED", "token": cand},
                        )
                        return True, f"Verified via HTTP file at {well_known_url}"
        except Exception as e:
            logger.debug(f"HTTP well-known verification error for {well_known_url}: {e}")

        # 4. Database-backed AssessmentScope records created by an ADMIN (SOW or Lab authorization)
        for scp in all_scopes:
            if scp.matches(clean_host) and scp.created_by:
                creator = await session.get(User, scp.created_by)
                if creator and ((creator.role or "").lower() == "admin" or getattr(creator, "is_admin", False)):
                    # Scopes requiring token challenge (rs-verify-...) must pass DNS/HTTP verification
                    if scp.scope_token and scp.scope_token.strip().startswith("rs-verify-"):
                        continue
                    target.verification_status = "VERIFIED"
                    target.verification_method = "LAB_SCOPE"
                    target.verified_at = target.verified_at or now
                    target.verification_error = None
                    await session.commit()
                    logger.info(f"Target '{hostname}' verified via admin-created verified scope '{scp.pattern}'.")
                    await AuditService.log_event(
                        session=session,
                        action="TARGET_VERIFICATION_ATTEMPT",
                        resource_type="Target",
                        resource_id=str(target.id),
                        status="success",
                        details={"hostname": clean_host, "method": "LAB_SCOPE", "status": "VERIFIED"},
                    )
                    return True, f"Verified via administrator-approved scope pattern '{scp.pattern}'."

        # If neither DNS, HTTP, nor admin scope verification succeeded
        target.verification_status = "FAILED"
        primary_token = target.verification_token or (candidate_tokens[0] if candidate_tokens else token)
        err_msg = (
            f"Target ownership verification failed for '{hostname}'. "
            f"Please publish either a DNS TXT record at _reconshield-verify.{clean_host} with value '{primary_token}' "
            f"or host a file at {well_known_url} containing the token."
        )
        target.verification_error = err_msg
        await session.commit()
        await AuditService.log_event(
            session=session,
            action="TARGET_VERIFICATION_ATTEMPT",
            resource_type="Target",
            resource_id=str(target.id),
            status="failure",
            details={"hostname": clean_host, "status": "FAILED", "reason": err_msg},
        )
        return False, err_msg
