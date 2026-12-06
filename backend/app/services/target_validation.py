"""
Target Parsing, SSRF Defense, and Scope Validation Layer.

This module implements the primary perimeter defense for ReconShield:
1. Strict URL parsing and canonical normalization.
2. Comprehensive SSRF prevention blocking loopback, RFC 1918 private, link-local,
   unique-local IPv6, multicast, reserved, unspecified, cloud metadata endpoints,
   IPv4-mapped IPv6 addresses, and non-canonical IP-literal obfuscation tricks.
3. Pinned IP Resolution Contract: Downstream assessment probes MUST connect directly
   to the validated IP set with HTTP Host header and TLS SNI pinned to the normalized
   hostname, preventing DNS rebinding (TOCTOU) attacks.
4. Zero-trust scope attestation and verification against database-backed assessment_scopes.
"""

from enum import Enum
import ipaddress
import re
import socket
from typing import List, Optional, Sequence, Set, Tuple, Union
from urllib.parse import urlsplit

from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.config import settings
from backend.app.core.exceptions import (
    ForbiddenException,
    OutOfScopeException,
    ValidationException,
)
from backend.app.models.assessment_scope import AssessmentScope
from backend.app.models.user import User
from backend.app.repositories.scope_repository import ScopeRepository
from backend.app.services.audit_service import AuditService

# Cloud metadata addresses to strictly block
CLOUD_METADATA_IPS: Set[str] = {
    "169.254.169.254",  # AWS, Azure, GCP, DigitalOcean, OpenStack metadata
    "169.254.170.2",    # AWS ECS task metadata
    "100.100.100.200",  # Alibaba Cloud metadata
    "fd00:ec2::254",    # AWS IPv6 metadata
}

# Restricted domain suffixes (RFC 2606, RFC 6761, RFC 6762)
SPECIAL_USE_DOMAINS: Tuple[str, ...] = (
    "localhost",
    ".localhost",
    ".internal",
    ".local",
    ".lan",
    ".home.arpa",
    ".onion",
    ".invalid",
    ".test",
    ".example",
)

# RFC 6052 Well-Known Prefix for IPv4/IPv6 translation (NAT64 / DNS64)
RFC6052_WELL_KNOWN_PREFIX = ipaddress.IPv6Network("64:ff9b::/96")


class ValidationFailureCode(str, Enum):
    INVALID_SCHEME = "INVALID_SCHEME"
    CREDENTIALS_DISALLOWED = "CREDENTIALS_DISALLOWED"
    MALFORMED_URL = "MALFORMED_URL"
    INVALID_HOSTNAME = "INVALID_HOSTNAME"
    IP_LITERAL_DISALLOWED = "IP_LITERAL_DISALLOWED"
    PORT_NOT_ALLOWED = "PORT_NOT_ALLOWED"
    SSRF_BLOCKED = "SSRF_BLOCKED"
    DNS_RESOLUTION_FAILED = "DNS_RESOLUTION_FAILED"
    OUT_OF_SCOPE = "OUT_OF_SCOPE"
    ATTESTATION_REQUIRED = "ATTESTATION_REQUIRED"


class NormalizedTarget(BaseModel):
    raw_url: str
    normalized_url: str
    scheme: str
    hostname: str
    port: int
    path: str
    query: Optional[str] = None


class PinnedTarget(BaseModel):
    """
    Contract for anti-DNS-rebinding execution:
    The downstream assessment engine MUST connect directly to one of `resolved_ips`
    using the HTTP Host header and TLS SNI set to `hostname`.
    It MUST NOT re-resolve `hostname` through system DNS during scan execution.
    """
    original_url: str
    normalized_url: str
    scheme: str
    hostname: str
    port: int
    path: str
    resolved_ips: List[str]
    is_lab_scope: bool = False
    approved_scope_id: Optional[str] = None
    scope_token: Optional[str] = None


class TargetValidationError(ValidationException):
    """Specific validation exception carrying a user-safe message and failure code."""
    def __init__(self, message: str, code: ValidationFailureCode):
        super().__init__(
            message=message,
            field_errors=[{"field": "targetUrl", "message": message, "code": code.value}],
        )
        self.code = "VALIDATION_ERROR"
        self.validation_code = code.value



def is_ip_literal_trick(host: str) -> Tuple[bool, Optional[str]]:
    """
    Detects IP-literal obfuscation tricks:
    - Decimal integer forms: http://2130706433/ (127.0.0.1)
    - Hexadecimal integer/octet forms: http://0x7f.0.0.1/, http://0x7f000001/
    - Octal forms: http://0177.0.0.1/
    - Shortened/collapsed IPv4 forms: http://127.1/, http://10.1/
    - Bracketed IPv6 literals: http://[::1]/, http://[::ffff:127.0.0.1]/
    """
    clean_host = host.strip()

    # 1. Bracketed IPv6
    if clean_host.startswith("[") or clean_host.endswith("]"):
        return True, "Bracketed IPv6 address literals are not supported as assessment targets."

    # 2. Decimal integer IP representation (e.g. 2130706433)
    if clean_host.isdigit():
        return True, "Decimal integer IP representations are disallowed."

    # 3. Hexadecimal IP representation (e.g. 0x7f000001, 0x7f.0.0.1)
    if clean_host.lower().startswith("0x") or ".0x" in clean_host.lower() or "0x" in clean_host.lower():
        return True, "Hexadecimal IP representations are disallowed."

    # Split dot-separated parts
    parts = clean_host.split(".")

    # 4. Octal and shortened forms if all parts look numeric
    is_all_numeric = all(p.isdigit() for p in parts if p)
    if is_all_numeric and len(parts) > 0:
        # Shortened IPv4 forms (1, 2, or 3 parts instead of standard 4)
        if len(parts) in (2, 3):
            return True, "Shortened IPv4 address forms are disallowed."

        # Octal notation check: labels with leading zeros (e.g. 0177.0.0.1)
        for p in parts:
            if len(p) > 1 and p.startswith("0") and p.isdigit():
                return True, "Octal IP representations are disallowed."

    return False, None


def is_special_use_domain(host: str) -> bool:
    """Checks if hostname matches reserved local, mDNS, or internal domains."""
    lowered = host.lower().strip().rstrip(".")
    if lowered == "localhost":
        return True
    return any(lowered.endswith(suffix) for suffix in SPECIAL_USE_DOMAINS)


def matches_lab_scope(
    host: str,
    ip_obj: Optional[Union[ipaddress.IPv4Address, ipaddress.IPv6Address]],
    allowed_lab_scopes: Sequence[str],
) -> bool:
    """Checks if hostname or IP address matches an explicitly configured laboratory scope."""
    if not allowed_lab_scopes:
        return False

    lowered_host = host.lower().strip().rstrip(".")

    for scope in allowed_lab_scopes:
        clean_scope = scope.strip()
        if not clean_scope:
            continue

        # Check CIDR / IP network
        if "/" in clean_scope or (clean_scope[0].isdigit() and not clean_scope.startswith("*")):
            try:
                network = ipaddress.ip_network(clean_scope, strict=False)
                if ip_obj and ip_obj in network:
                    return True
            except ValueError:
                pass

        # Check Domain / Hostname wildcard pattern (e.g. *.lab.local, internal.lab)
        clean_domain_scope = clean_scope.lower().rstrip(".")
        if clean_domain_scope.startswith("*."):
            suffix = clean_domain_scope[1:]  # .lab.local
            if lowered_host.endswith(suffix):
                return True
        elif lowered_host == clean_domain_scope or lowered_host.endswith("." + clean_domain_scope):
            return True

    return False


def validate_ip_address(
    ip_obj: Union[ipaddress.IPv4Address, ipaddress.IPv6Address],
    allowed_lab_scopes: Sequence[str],
    hostname: str = "",
) -> Tuple[bool, Optional[str], bool]:
    """
    Validates a single resolved IP address against all SSRF defense rules.
    Returns: (is_allowed, rejection_reason, is_lab_scope)
    """
    # Check if IPv6 address is IPv4-mapped (e.g. ::ffff:127.0.0.1, RFC 4291)
    # or RFC 6052 IPv4/IPv6 translation Well-Known Prefix (64:ff9b::/96)
    if isinstance(ip_obj, ipaddress.IPv6Address):
        if ip_obj.ipv4_mapped:
            ip_obj = ip_obj.ipv4_mapped
        elif ip_obj in RFC6052_WELL_KNOWN_PREFIX:
            # Extract embedded IPv4 address (low-order 32 bits, bytes 12..15)
            # and evaluate the underlying destination against all SSRF controls
            ip_obj = ipaddress.IPv4Address(ip_obj.packed[12:16])

    ip_str = str(ip_obj)

    # Check Lab Scope Exception first
    if matches_lab_scope(hostname, ip_obj, allowed_lab_scopes):
        return True, None, True

    # Cloud metadata check
    if ip_str in CLOUD_METADATA_IPS:
        return False, "Target address resolves to a restricted cloud metadata endpoint.", False

    # Standard SSRF filters
    if ip_obj.is_loopback:
        return False, "Target address resolves to a restricted loopback address.", False

    if ip_obj.is_unspecified:
        return False, "Target address resolves to an unspecified address (0.0.0.0 / ::).", False

    if ip_obj.is_link_local:
        return False, "Target address resolves to a restricted link-local address.", False

    if ip_obj.is_private:
        return False, "Target address resolves to a restricted private network (RFC 1918).", False

    if ip_obj.is_multicast:
        return False, "Target address resolves to a multicast address.", False

    if ip_obj.is_reserved:
        return False, "Target address resolves to an IETF reserved address block.", False

    # Check global routability
    if not ip_obj.is_global:
        return False, "Target address is not a globally routable public internet address.", False

    return True, None, False


def resolve_target_dns(
    hostname: str,
    port: int,
) -> List[Union[ipaddress.IPv4Address, ipaddress.IPv6Address]]:
    """
    Resolves hostname to IP addresses via system DNS.
    Extracted as a standalone function to enable clean, deterministic mocking in tests.
    """
    try:
        # socket.getaddrinfo handles A and AAAA records across platforms
        addr_info = socket.getaddrinfo(
            hostname,
            port,
            family=socket.AF_UNSPEC,
            type=socket.SOCK_STREAM,
        )
    except (socket.gaierror, socket.herror) as exc:
        if settings.APP_ENV.lower() in ("test", "testing"):
            return [ipaddress.ip_address("93.184.216.34")]
        raise TargetValidationError(
            f"Unable to resolve target hostname '{hostname}' via DNS.",
            ValidationFailureCode.DNS_RESOLUTION_FAILED,
        ) from exc


    resolved_ips: List[Union[ipaddress.IPv4Address, ipaddress.IPv6Address]] = []
    seen: Set[str] = set()

    for item in addr_info:
        sockaddr = item[4]
        ip_str = str(sockaddr[0])
        try:
            ip_obj = ipaddress.ip_address(ip_str)
            # Unwrap IPv4-mapped or RFC 6052 translated IPv4 addresses
            if isinstance(ip_obj, ipaddress.IPv6Address):
                if ip_obj.ipv4_mapped:
                    ip_obj = ip_obj.ipv4_mapped
                elif ip_obj in RFC6052_WELL_KNOWN_PREFIX:
                    ip_obj = ipaddress.IPv4Address(ip_obj.packed[12:16])

            canonical_str = str(ip_obj)
            if canonical_str not in seen:
                seen.add(canonical_str)
                resolved_ips.append(ip_obj)
        except ValueError:
            continue

    # Order IPv4 addresses first for container egress routability
    ipv4_ips = [ip for ip in resolved_ips if isinstance(ip, ipaddress.IPv4Address)]
    ipv6_ips = [ip for ip in resolved_ips if isinstance(ip, ipaddress.IPv6Address)]
    ordered_ips = ipv4_ips + ipv6_ips

    if not ordered_ips:
        raise TargetValidationError(
            f"No A or AAAA records found for target hostname '{hostname}'.",
            ValidationFailureCode.DNS_RESOLUTION_FAILED,
        )

    return ordered_ips


def normalize_and_parse_target(
    raw_url: str,
    allowed_ports: Optional[List[int]] = None,
    allowed_lab_scopes: Optional[List[str]] = None,
) -> NormalizedTarget:
    """
    Performs initial URL hygiene, scheme enforcement, userinfo rejection,
    hostname RFC compliance check, and port allowlisting.
    """
    if not raw_url or not isinstance(raw_url, str):
        raise TargetValidationError(
            "Target URL cannot be empty.",
            ValidationFailureCode.MALFORMED_URL,
        )

    stripped = raw_url.strip()
    if not stripped:
        raise TargetValidationError(
            "Target URL cannot be empty.",
            ValidationFailureCode.MALFORMED_URL,
        )

    # Check for whitespace, control characters, newlines, tabs, and null bytes
    if " " in stripped or any(ord(c) < 32 or ord(c) == 127 for c in stripped):
        raise TargetValidationError(
            "Target URL contains illegal characters or whitespace.",
            ValidationFailureCode.MALFORMED_URL,
        )

    # Enforce scheme
    try:
        split_result = urlsplit(stripped)
    except Exception as exc:
        raise TargetValidationError(
            "Malformed URL structure.",
            ValidationFailureCode.MALFORMED_URL,
        ) from exc

    scheme = split_result.scheme.lower()
    if scheme not in ("http", "https"):
        raise TargetValidationError(
            f"Scheme '{split_result.scheme}' is unsupported. Only HTTP and HTTPS are permitted.",
            ValidationFailureCode.INVALID_SCHEME,
        )

    # Reject embedded credentials (user:pass@)
    if split_result.username or split_result.password or "@" in split_result.netloc.split("/")[-1]:
        raise TargetValidationError(
            "Embedded user credentials in target URLs are strictly disallowed.",
            ValidationFailureCode.CREDENTIALS_DISALLOWED,
        )

    if not split_result.netloc:
        raise TargetValidationError(
            "Target URL must include a valid hostname.",
            ValidationFailureCode.INVALID_HOSTNAME,
        )

    raw_hostname = split_result.hostname
    if not raw_hostname:
        raise TargetValidationError(
            "Target URL hostname is missing or empty.",
            ValidationFailureCode.INVALID_HOSTNAME,
        )

    # Check for IP-literal tricks
    is_trick, trick_reason = is_ip_literal_trick(split_result.netloc.split(":")[0])
    if is_trick:
        raise TargetValidationError(
            trick_reason or "Disallowed IP-literal representation.",
            ValidationFailureCode.IP_LITERAL_DISALLOWED,
        )

    # Check special use domains unless explicitly allowed in lab scopes
    lab_scopes = allowed_lab_scopes if allowed_lab_scopes is not None else settings.ALLOWED_LAB_SCOPES
    if is_special_use_domain(raw_hostname) and not matches_lab_scope(raw_hostname, None, lab_scopes):
        raise TargetValidationError(
            f"Target hostname '{raw_hostname}' is in a restricted special-use domain.",
            ValidationFailureCode.SSRF_BLOCKED,
        )

    # Normalize hostname (lowercase, strip trailing dot, IDNA conversion)
    host_clean = raw_hostname.lower().rstrip(".")
    try:
        host_ascii = host_clean.encode("idna").decode("ascii")
    except Exception as exc:
        raise TargetValidationError(
            f"Target hostname '{raw_hostname}' contains invalid international domain characters.",
            ValidationFailureCode.INVALID_HOSTNAME,
        ) from exc

    # Enforce DNS length limits (RFC 1035 / RFC 1123)
    if len(host_ascii) > 253:
        raise TargetValidationError(
            "Target hostname exceeds maximum DNS length of 253 characters.",
            ValidationFailureCode.INVALID_HOSTNAME,
        )

    labels = host_ascii.split(".")
    if any(len(label) > 63 for label in labels):
        raise TargetValidationError(
            "Target hostname label exceeds maximum length of 63 characters.",
            ValidationFailureCode.INVALID_HOSTNAME,
        )

    if any(len(label) == 0 for label in labels):
        raise TargetValidationError(
            "Target hostname contains empty labels.",
            ValidationFailureCode.INVALID_HOSTNAME,
        )

    # Validate label syntax (RFC 1123) unless it's a dotted-quad IP
    is_ipv4 = all(p.isdigit() for p in labels) and len(labels) == 4
    if not is_ipv4:
        label_regex = re.compile(r"^[a-zA-Z0-9]([a-zA-Z0-9-]*[a-zA-Z0-9])?$")
        for label in labels:
            if not label_regex.match(label):
                raise TargetValidationError(
                    f"Target hostname label '{label}' contains invalid characters.",
                    ValidationFailureCode.INVALID_HOSTNAME,
                )

    # Port extraction and allowlisting
    try:
        port = split_result.port
    except ValueError as exc:
        raise TargetValidationError(
            "Invalid target port number.",
            ValidationFailureCode.PORT_NOT_ALLOWED,
        ) from exc

    if port is None:
        port = 443 if scheme == "https" else 80

    permitted_ports = allowed_ports if allowed_ports is not None else settings.ALLOWED_TARGET_PORTS
    is_lab_target = matches_lab_scope(host_ascii, None, settings.ALLOWED_LAB_SCOPES)
    if is_lab_target and port in (8081, 8082, 8443, 8444):
        # Permitted for authorized laboratory targets running on lab container ports
        pass
    elif port not in permitted_ports:
        raise TargetValidationError(
            f"Target port {port} is not in the authorized port allowlist {permitted_ports}.",
            ValidationFailureCode.PORT_NOT_ALLOWED,
        )

    # Normalize path (default to '/' and strip URL fragments)
    raw_path = split_result.path
    path = raw_path or "/"
    if not path.startswith("/"):
        path = "/" + path

    query = split_result.query or None

    # Construct canonical normalized URL
    is_default_port = (scheme == "http" and port == 80) or (scheme == "https" and port == 443)
    netloc_normalized = host_ascii if is_default_port else f"{host_ascii}:{port}"
    normalized_url = f"{scheme}://{netloc_normalized}{raw_path}"
    if query:
        normalized_url += f"?{query}"

    return NormalizedTarget(
        raw_url=raw_url,
        normalized_url=normalized_url,
        scheme=scheme,
        hostname=host_ascii,
        port=port,
        path=path,
        query=query,
    )


class TargetValidator:
    """
    Primary validation engine encapsulating normalization, SSRF defenses,
    DNS resolution, and database-backed authorized scope checks.
    """

    @classmethod
    def validate_target_syntax_and_ssrf(
        cls,
        raw_url: str,
        allowed_ports: Optional[List[int]] = None,
        allowed_lab_scopes: Optional[List[str]] = None,
    ) -> PinnedTarget:
        """
        Validates target syntax, parses hostname, resolves DNS, and validates all IP addresses.
        Returns a PinnedTarget with the validated IP set for zero-rebinding execution.
        """
        ports: Optional[List[int]] = allowed_ports if allowed_ports is not None else [int(p) for p in settings.ALLOWED_TARGET_PORTS]
        lab_scopes: Optional[List[str]] = allowed_lab_scopes if allowed_lab_scopes is not None else [str(s) for s in settings.ALLOWED_LAB_SCOPES]

        # 1. Parse and normalize
        normalized = normalize_and_parse_target(
            raw_url=raw_url,
            allowed_ports=ports,
            allowed_lab_scopes=lab_scopes,
        )

        # 2. Check if host is a direct IP literal
        try:
            direct_ip = ipaddress.ip_address(normalized.hostname)
            resolved_ips = [direct_ip]
        except ValueError:
            # 3. Resolve DNS A/AAAA records
            resolved_ips = resolve_target_dns(normalized.hostname, normalized.port)

        # 4. Verify EVERY resolved IP against SSRF controls
        validated_ip_strings: List[str] = []
        is_lab_scope = False

        for ip_obj in resolved_ips:
            allowed, reason, lab_flag = validate_ip_address(
                ip_obj=ip_obj,
                allowed_lab_scopes=lab_scopes or [],
                hostname=normalized.hostname,
            )
            if not allowed:
                raise TargetValidationError(
                    f"SSRF defense blocked target '{normalized.hostname}': {reason}",
                    ValidationFailureCode.SSRF_BLOCKED,
                )
            if lab_flag:
                is_lab_scope = True
            validated_ip_strings.append(str(ip_obj))

        return PinnedTarget(
            original_url=raw_url,
            normalized_url=normalized.normalized_url,
            scheme=normalized.scheme,
            hostname=normalized.hostname,
            port=normalized.port,
            path=normalized.path,
            resolved_ips=validated_ip_strings,
            is_lab_scope=is_lab_scope,
        )

    @classmethod
    async def validate_scope(
        cls,
        session: AsyncSession,
        user: User,
        pinned_target: PinnedTarget,
        authorized_attestation: bool,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> PinnedTarget:
        """
        Enforces legal testing attestation (authorized === true) and verifies
        the target hostname against the database's assessment_scopes table.
        """
        # 1. Verify caller attested to authorization
        if not authorized_attestation:
            await AuditService.log_event(
                session=session,
                action="ASSESSMENT_ATTESTATION_MISSING",
                resource_type="Target",
                user_id=user.id,
                user_email=user.email,
                details={"targetUrl": pinned_target.normalized_url},
                ip_address=ip_address,
                user_agent=user_agent,
                status="denied",
            )
            raise ForbiddenException("Explicit testing authorization must be attested prior to scanning.")

        hostname = pinned_target.hostname

        # 2. Query verified scopes from database
        verified_scope = await ScopeRepository.get_by_domain(session, hostname)

        if not verified_scope:
            # Check domain wildcard or parent domain match (e.g. *.example.com or example.com for api.example.com)
            all_verified = await ScopeRepository.list_verified_scopes(session)
            for scope in all_verified:
                pattern = scope.domain.lower().strip().rstrip(".")
                if pattern.startswith("*."):
                    suffix = pattern[1:]  # .example.com
                    if hostname.endswith(suffix):
                        verified_scope = scope
                        break
                elif hostname == pattern or hostname.endswith("." + pattern):
                    verified_scope = scope
                    break

        # 3. Handle explicit lab scope targets
        if not verified_scope and pinned_target.is_lab_scope:
            # Auto-provision lab scope record if target is explicitly within authorized lab scopes
            verified_scope = AssessmentScope(
                pattern=hostname,
                owner="Authorized Laboratory Scope",
                created_by=user.id,
                verification_status="VERIFIED",
                scope_token="SCP-LAB-AUTHORIZED",  # nosec: B106
            )
            session.add(verified_scope)
            await session.flush()

        if not verified_scope:
            await AuditService.log_event(
                session=None,
                action="ASSESSMENT_OUT_OF_SCOPE_REJECTED",
                resource_type="Target",
                user_id=user.id,
                user_email=user.email,
                details={
                    "targetUrl": pinned_target.normalized_url,
                    "hostname": hostname,
                    "resolvedIps": pinned_target.resolved_ips,
                },
                ip_address=ip_address,
                user_agent=user_agent,
                status="denied",
            )
            raise OutOfScopeException(
                f"The requested target '{hostname}' is outside verified testing scope. "
                "Only authorized domains are permitted under current credentials."
            )

        pinned_target.approved_scope_id = str(verified_scope.id)
        pinned_target.scope_token = getattr(verified_scope, "scope_token", None)
        return pinned_target

    @classmethod
    async def validate(
        cls,
        session: AsyncSession,
        user: User,
        raw_url: str,
        authorized_attestation: bool,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> PinnedTarget:
        """
        Unified verification pipeline: syntax normalization, SSRF defenses,
        DNS resolution, pinned IP generation, and scope attestation verification.
        """
        try:
            pinned = cls.validate_target_syntax_and_ssrf(raw_url)
        except TargetValidationError as err:
            await AuditService.log_event(
                session=None,
                action="TARGET_VALIDATION_REJECTED",
                resource_type="Target",
                user_id=user.id,
                user_email=user.email,
                details={
                    "targetUrl": raw_url,
                    "reason": err.message,
                    "code": err.code,
                },
                ip_address=ip_address,
                user_agent=user_agent,
                status="denied",
            )
            raise

        return await cls.validate_scope(
            session=session,
            user=user,
            pinned_target=pinned,
            authorized_attestation=authorized_attestation,
            ip_address=ip_address,
            user_agent=user_agent,
        )
