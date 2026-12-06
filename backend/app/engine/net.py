import asyncio
from dataclasses import dataclass, field
from datetime import datetime, timezone
import ipaddress
import logging
import socket
import ssl
import time
from typing import (
    Any,
    Callable,
    Dict,
    List,
    Mapping,
    Optional,
    Sequence,
    Set,
    Tuple,
    Union,
)
from urllib.parse import parse_qsl, urlencode, urljoin, urlsplit, urlunsplit

import httpcore
from httpcore._backends.auto import AutoBackend
import httpx
from cryptography import x509
from cryptography.hazmat.primitives.asymmetric import ec, rsa
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from backend.app.core.config import settings
from backend.app.core.exceptions import OutOfScopeException
from backend.app.db.base import coerce_uuid
from backend.app.models.request_log import RequestLog
from backend.app.services.target_validation import (
    validate_ip_address,
    RFC6052_WELL_KNOWN_PREFIX,
)

logger = logging.getLogger("reconshield.engine.net")

# ==============================================================================
# 1. Custom Exceptions
# ==============================================================================


class NetworkSecurityError(Exception):
    """Base exception for all security violations within the audited network client."""


class SSRFBlockedError(NetworkSecurityError):
    """Raised when an outbound connection attempts to reach a private, loopback, or metadata IP."""


class DNSRebindingDetectedError(SSRFBlockedError):
    """Raised when host re-resolution detects an unauthorized IP change or private IP address."""


class OutOfScopeRedirectError(NetworkSecurityError):
    """Raised when an outbound request attempts to cross authorized scope boundaries."""


class TooManyRedirectsError(NetworkSecurityError):
    """Raised when a request chain exceeds the configured maximum redirect hops."""


class RedirectLoopError(TooManyRedirectsError):
    """Raised when a cyclical redirect loop is detected."""


class OversizedResponseError(NetworkSecurityError):
    """Raised when a response body exceeds the maximum permitted byte cap."""


class OversizedHeaderError(NetworkSecurityError):
    """Raised when response headers exceed the maximum permitted header size cap."""


class RateLimitExceededError(NetworkSecurityError):
    """Raised when the requests-per-second limit for a target is violated."""


class ConcurrencyLimitExceededError(NetworkSecurityError):
    """Raised when the job or global concurrency limit is breached."""


class RequestBudgetExceededError(NetworkSecurityError):
    """Raised when a job exceeds its total allocated request budget."""


class EngineKillSwitchActiveError(NetworkSecurityError):
    """Raised when the global emergency kill-switch is active."""


class AssessmentCancelledError(NetworkSecurityError):
    """Raised when outbound requests are halted due to job cancellation."""


# ==============================================================================
# 2. Secret Redaction Utilities
# ==============================================================================

SENSITIVE_PARAM_NAMES: Set[str] = {
    "password",
    "pass",
    "pwd",
    "token",
    "access_token",
    "auth_token",
    "id_token",
    "refresh_token",
    "api_key",
    "apikey",
    "key",
    "secret",
    "client_secret",
    "auth",
    "authorization",
    "sig",
    "signature",
    "session",
    "session_id",
}

SENSITIVE_HEADER_NAMES: Set[str] = {
    "authorization",
    "proxy-authorization",
    "cookie",
    "set-cookie",
    "x-api-key",
    "x-auth-token",
    "x-access-token",
    "x-csrf-token",
    "x-xsrf-token",
}


def redact_secrets_from_url(url: str) -> str:
    """
    Redacts basic authentication credentials and sensitive query parameters from URLs.
    Example:
        http://user:pass@host/api?token=secret123 -> http://user:[REDACTED]@host/api?token=%5BREDACTED%5D
    """
    try:
        parsed = urlsplit(url)
    except Exception:
        return "[MALFORMED_URL]"

    netloc = parsed.netloc
    if "@" in netloc:
        user_info, host_port = netloc.rsplit("@", 1)
        if ":" in user_info:
            user, _ = user_info.split(":", 1)
            netloc = f"{user}:[REDACTED]@{host_port}"
        else:
            netloc = f"[REDACTED]@{host_port}"

    query_parts = []
    if parsed.query:
        for k, v in parse_qsl(parsed.query, keep_blank_values=True):
            if k.lower() in SENSITIVE_PARAM_NAMES:
                query_parts.append((k, "[REDACTED]"))
            else:
                query_parts.append((k, v))

    clean_query = urlencode(query_parts, safe="[]:") if query_parts or parsed.query else ""
    return urlunsplit((parsed.scheme, netloc, parsed.path, clean_query, parsed.fragment))


def redact_secrets_from_headers(headers: Mapping[str, str]) -> Dict[str, str]:
    """Redacts known sensitive headers (Authorization, Cookie, API keys, etc.)."""
    sanitized: Dict[str, str] = {}
    for k, v in headers.items():
        if k.lower() in SENSITIVE_HEADER_NAMES:
            sanitized[k] = "[REDACTED]"
        else:
            sanitized[k] = v
    return sanitized


def redact_secrets_from_text(text: Optional[str]) -> Optional[str]:
    """
    Redacts tokens, credentials, cookies, and secret parameters from arbitrary evidence text.
    Handles:
    - Authorization headers: 'Bearer <token>', 'Basic <b64>'
    - Cookie values: 'Set-Cookie: session=xyz;', 'Cookie: token=xyz'
    - Passwords and keys in URLs: 'https://user:pass@host', '?token=abc&key=123'
    """
    if not text:
        return text

    import re

    # Redact Authorization header values
    cleaned = re.sub(
        r"(?i)(authorization\s*:\s*)(bearer|basic|token)\s+[^\s,;]+",
        r"\1\2 [REDACTED]",
        text,
    )
    # Redact Bearer tokens directly
    cleaned = re.sub(
        r"(?i)\bbearer\s+[a-zA-Z0-9_\-\.\~]{8,}\b",
        "Bearer [REDACTED]",
        cleaned,
    )
    # Redact Cookie / Set-Cookie values
    cleaned = re.sub(
        r"(?i)(set-cookie\s*:\s*|cookie\s*:\s*)([a-zA-Z0-9_\-]+)=([^;,\r\n]+)",
        r"\1\2=[REDACTED]",
        cleaned,
    )
    # Redact credentials in URLs: https://user:pass@host
    cleaned = re.sub(
        r"(https?://)([^:\s/@]+):([^@\s/]+)@",
        r"\1\2:[REDACTED]@",
        cleaned,
    )
    # Redact query param secrets: ?token=xyz, &api_key=xyz, &password=xyz
    cleaned = re.sub(
        r"(?i)([?&](?:token|access_token|auth|key|apikey|api_key|secret|password|pwd|pass)=)[^&\s#]+",
        r"\1[REDACTED]",
        cleaned,
    )
    return cleaned


def redact_secrets_from_evidence(evidence: Any) -> Any:
    """Recursively walks evidence structures (dict, list, str) and redacts all secrets."""
    if isinstance(evidence, str):
        return redact_secrets_from_text(evidence)
    elif isinstance(evidence, dict):
        sanitized = {}
        for k, v in evidence.items():
            k_lower = str(k).lower()
            if any(s in k_lower for s in ("cookie", "auth", "token", "secret", "password", "key", "credential")):
                sanitized[k] = "[REDACTED]"
            else:
                sanitized[k] = redact_secrets_from_evidence(v)
        return sanitized
    elif isinstance(evidence, (list, tuple)):
        return [redact_secrets_from_evidence(item) for item in evidence]
    return evidence


# ==============================================================================
# 3. Rate Limiter, Concurrency, and Budget Manager
# ==============================================================================


class TokenBucketRateLimiter:
    """Per-target token-bucket rate limiter enforcing requests-per-second caps."""

    def __init__(self, rate_rps: float = 5.0, burst: float = 10.0) -> None:
        self.rate = rate_rps
        self.burst = burst
        self.tokens = burst
        self.last_update = time.monotonic()
        self._lock = asyncio.Lock()

    async def acquire(self) -> None:
        async with self._lock:
            now = time.monotonic()
            elapsed = now - self.last_update
            self.last_update = now
            self.tokens = min(self.burst, self.tokens + elapsed * self.rate)

            if self.tokens < 1.0:
                wait_time = (1.0 - self.tokens) / self.rate
                await asyncio.sleep(wait_time)
                self.tokens = 0.0
            else:
                self.tokens -= 1.0


class NetworkResourceManager:
    """
    Singleton tracking global concurrency, per-job concurrency, per-target rate limiting,
    and per-job outbound request budgets.
    """

    def __init__(
        self,
        global_concurrency: int = 20,
        job_concurrency: int = 5,
        default_rps: float = 5.0,
        default_budget: int = 100,
    ) -> None:
        self.global_semaphore = asyncio.Semaphore(global_concurrency)
        self.job_concurrency_limit = job_concurrency
        self.default_rps = default_rps
        self.default_budget = default_budget

        self._job_semaphores: Dict[str, asyncio.Semaphore] = {}
        self._target_limiters: Dict[str, TokenBucketRateLimiter] = {}
        self._job_budgets: Dict[str, int] = {}
        self._job_counts: Dict[str, int] = {}
        self._lock = asyncio.Lock()

    async def get_job_semaphore(self, job_id: str) -> asyncio.Semaphore:
        async with self._lock:
            if job_id not in self._job_semaphores:
                self._job_semaphores[job_id] = asyncio.Semaphore(self.job_concurrency_limit)
            return self._job_semaphores[job_id]

    async def get_target_limiter(self, hostname: str) -> TokenBucketRateLimiter:
        clean_host = hostname.lower().strip()
        async with self._lock:
            if clean_host not in self._target_limiters:
                self._target_limiters[clean_host] = TokenBucketRateLimiter(rate_rps=self.default_rps)
            return self._target_limiters[clean_host]

    async def check_and_increment_budget(self, job_id: Optional[str]) -> None:
        if not job_id:
            return
        async with self._lock:
            current = self._job_counts.get(job_id, 0)
            budget = self._job_budgets.get(job_id, self.default_budget)
            if current >= budget:
                raise RequestBudgetExceededError(
                    f"Job '{job_id}' exceeded outbound request budget of {budget} requests."
                )
            self._job_counts[job_id] = current + 1

    async def set_job_budget(self, job_id: str, budget: int) -> None:
        async with self._lock:
            self._job_budgets[job_id] = budget


_global_resource_manager = NetworkResourceManager(
    global_concurrency=settings.ENGINE_GLOBAL_CONCURRENCY,
    job_concurrency=settings.ENGINE_JOB_CONCURRENCY,
    default_rps=settings.ENGINE_RATE_LIMIT_RPS,
    default_budget=settings.ENGINE_REQUEST_BUDGET_PER_JOB,
)


def get_resource_manager() -> NetworkResourceManager:
    return _global_resource_manager


# ==============================================================================
# 4. Anti-Rebinding DNS Resolution & Custom Transport
# ==============================================================================

DNSResolverType = Callable[[str, int], Union[List[str], Sequence[str]]]


def default_dns_resolver(host: str, port: int) -> List[str]:
    """Default DNS resolver using system socket.getaddrinfo."""
    try:
        addr_info = socket.getaddrinfo(
            host,
            port,
            family=socket.AF_UNSPEC,
            type=socket.SOCK_STREAM,
        )
    except socket.gaierror as e:
        raise SSRFBlockedError(f"DNS resolution failed for host '{host}': {e}") from e

    ips: List[str] = []
    seen: Set[str] = set()
    for item in addr_info:
        sockaddr = item[4]
        ip_str = str(sockaddr[0])
        try:
            ip_obj = ipaddress.ip_address(ip_str)
            if isinstance(ip_obj, ipaddress.IPv6Address):
                if ip_obj.ipv4_mapped:
                    ip_obj = ip_obj.ipv4_mapped
                elif ip_obj in RFC6052_WELL_KNOWN_PREFIX:
                    ip_obj = ipaddress.IPv4Address(ip_obj.packed[12:16])
            canonical_ip = str(ip_obj)
        except ValueError:
            canonical_ip = ip_str

        if canonical_ip not in seen:
            seen.add(canonical_ip)
            ips.append(canonical_ip)

    # Order IPv4 addresses first for container egress routability
    ipv4_ips = [ip for ip in ips if ":" not in ip]
    ipv6_ips = [ip for ip in ips if ":" in ip]
    ordered_ips = ipv4_ips + ipv6_ips

    if not ordered_ips:
        raise SSRFBlockedError(f"No IP records returned for host '{host}'")
    return ordered_ips


class SSRFSafeNetworkBackend(AutoBackend):
    """
    Audited httpcore network backend enforcing:
    1. Re-resolution and validation of all IPs on EVERY connection attempt.
    2. Connection directly to the validated IP (prevents DNS rebinding TOCTOU).
    3. Proper TLS SNI and cert verification against original hostname.
    """

    def __init__(
        self,
        allowed_lab_scopes: Optional[Sequence[str]] = None,
        dns_resolver: Optional[DNSResolverType] = None,
        pinned_ip: Optional[str] = None,
    ) -> None:
        super().__init__()
        self.allowed_lab_scopes = allowed_lab_scopes or settings.ALLOWED_LAB_SCOPES
        self.dns_resolver = dns_resolver or default_dns_resolver
        self.pinned_ip = pinned_ip
        self.last_connected_ip: Optional[str] = None

    async def connect_tcp(
        self,
        host: str,
        port: int,
        timeout: Optional[float] = None,
        local_address: Optional[str] = None,
        socket_options: Any = None,
    ) -> httpcore.AsyncNetworkStream:
        """
        Intercepts TCP socket creation:
        Validates target IP against SSRF rules, and connects directly to the validated IP.
        """
        target_ip: str

        if self.pinned_ip:
            target_ip = self.pinned_ip
            # Re-validate pinned IP against SSRF
            ip_obj = ipaddress.ip_address(target_ip)
            is_allowed, reason, _ = validate_ip_address(
                ip_obj, self.allowed_lab_scopes, hostname=host
            )
            if not is_allowed:
                raise SSRFBlockedError(f"Pinned IP '{target_ip}' rejected: {reason}")
        else:
            # Re-resolve host at connection time (anti-DNS rebinding)
            ips = self.dns_resolver(host, port)
            if not ips:
                raise SSRFBlockedError(f"DNS resolution yielded no IPs for '{host}'")

            # Validate EVERY resolved address
            for ip_str in ips:
                ip_obj = ipaddress.ip_address(ip_str)
                is_allowed, reason, _ = validate_ip_address(
                    ip_obj, self.allowed_lab_scopes, hostname=host
                )
                if not is_allowed:
                    raise SSRFBlockedError(
                        f"SSRF violation: Host '{host}' resolved to restricted address '{ip_str}': {reason}"
                    )

            target_ip = ips[0]

        self.last_connected_ip = target_ip
        logger.debug(f"Connecting to validated IP '{target_ip}' for host '{host}:{port}'")

        # Physically connect to the validated IP
        stream = await super().connect_tcp(
            host=target_ip,
            port=port,
            timeout=timeout,
            local_address=local_address,
            socket_options=socket_options,
        )
        return stream


class AuditedAsyncHTTPTransport(httpx.AsyncHTTPTransport):
    """
    httpx transport bound to the SSRFSafeNetworkBackend.
    Ensures connection isolation and custom DNS validation.
    """

    def __init__(
        self,
        network_backend: SSRFSafeNetworkBackend,
        verify: Any = True,
        **kwargs: Any,
    ) -> None:
        super().__init__(verify=verify, **kwargs)
        self.network_backend = network_backend
        # Inject custom backend into connection pool
        self._pool._network_backend = network_backend


# ==============================================================================
# 5. Audited Network Client & Observation Types
# ==============================================================================


@dataclass
class CrossScopeRedirectObservation:
    """Record of a redirect pointing outside the authorized assessment scope."""
    source_url: str
    target_url: str
    status_code: int
    hostname: str
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    is_in_scope: bool = False
    requires_authorization: bool = True


def matches_hostname(host: str, san_list: Sequence[str], common_name: Optional[str] = None) -> bool:
    """Matches a target hostname against certificate SAN entries and subject Common Name."""
    clean_host = host.lower().strip()
    if not clean_host:
        return False

    patterns: List[str] = [s.lower().strip() for s in san_list]
    if not patterns and common_name:
        patterns = [common_name.lower().strip()]

    for pat in patterns:
        if pat == clean_host:
            return True
        if pat.startswith("*."):
            suffix = pat[1:]  # .example.com
            if clean_host.endswith(suffix):
                prefix = clean_host[:-len(suffix)]
                if "." not in prefix and len(prefix) > 0:
                    return True
    return False


@dataclass
class CertificateInfo:
    """Detailed cryptographic and validity metadata extracted from a peer TLS certificate."""
    subject: str
    issuer: str
    serial_number: str
    not_before: datetime
    not_after: datetime
    days_until_expiry: float
    is_expired: bool
    is_expiring_soon_14: bool
    is_expiring_soon_30: bool
    is_self_signed: bool
    hostname_matches: bool
    san_list: List[str]
    signature_algorithm: str
    is_weak_signature: bool
    public_key_type: str
    key_size: int
    is_weak_key_size: bool
    chain_valid: bool
    chain_error: Optional[str] = None
    raw_der: Optional[bytes] = None


@dataclass
class AuditedResponse:
    """Enriched response object carrying network evidence and audit metadata."""
    status_code: int
    headers: Dict[str, str]
    content: bytes
    text: str
    url: str
    initial_url: str
    connected_ip: Optional[str]
    duration_ms: float
    redirect_history: List[str]
    cross_scope_redirect: Optional[CrossScopeRedirectObservation] = None
    redirect_chain: List[Tuple[int, str]] = field(default_factory=list)

    def json(self) -> Any:
        """Parses the response text as JSON."""
        import json
        return json.loads(self.text)


ScopeCheckerType = Callable[[str], bool]


class AuditedNetworkClient:
    """
    The sole authorized outbound network client for ReconShield.
    Enforces:
    - Custom transport with IP pinning and anti-DNS rebinding
    - Manual 5-hop redirect loop with scope re-validation on every hop
    - Mandatory response body & header size caps
    - Connect and read timeouts
    - Per-target rate limiting & concurrency limits
    - Global emergency kill-switch and job cancellation checks
    - Secret-redacted audit logging to request_logs
    """

    def __init__(
        self,
        job_id: Optional[Union[str, Any]] = None,
        assessment_id: Optional[Union[str, Any]] = None,
        allowed_lab_scopes: Optional[Sequence[str]] = None,
        scope_checker: Optional[ScopeCheckerType] = None,
        dns_resolver: Optional[DNSResolverType] = None,
        pinned_ip: Optional[str] = None,
        session_factory: Optional[async_sessionmaker[AsyncSession]] = None,
        cancel_token: Optional[Callable[[], bool]] = None,
        connect_timeout: float = settings.ENGINE_CONNECT_TIMEOUT_SECONDS,
        read_timeout: float = settings.ENGINE_READ_TIMEOUT_SECONDS,
        max_redirects: int = settings.ENGINE_MAX_REDIRECTS,
        max_response_bytes: int = settings.ENGINE_MAX_RESPONSE_BYTES,
        max_header_bytes: int = settings.ENGINE_MAX_HEADER_BYTES,
        verify_ssl: bool = True,
        profile: str = "BASIC",
        ownership_verified: bool = False,
    ) -> None:
        self.job_id = str(job_id) if job_id else None
        self.assessment_id = str(assessment_id) if assessment_id else None
        self.allowed_lab_scopes = allowed_lab_scopes or settings.ALLOWED_LAB_SCOPES
        self.scope_checker = scope_checker
        self.dns_resolver = dns_resolver or default_dns_resolver
        self.pinned_ip = pinned_ip
        self.session_factory = session_factory
        self.cancel_token = cancel_token
        self.profile = profile
        self.ownership_verified = ownership_verified

        self.connect_timeout = connect_timeout
        self.read_timeout = read_timeout
        self.max_redirects = max_redirects
        self.max_response_bytes = max_response_bytes
        self.max_header_bytes = max_header_bytes
        self.verify_ssl = verify_ssl

        self.user_agent = settings.ENGINE_USER_AGENT
        self.resource_mgr = get_resource_manager()

        # Build custom transport
        self.network_backend = SSRFSafeNetworkBackend(
            allowed_lab_scopes=self.allowed_lab_scopes,
            dns_resolver=self.dns_resolver,
            pinned_ip=self.pinned_ip,
        )
        self.transport = AuditedAsyncHTTPTransport(
            network_backend=self.network_backend,
            verify=self.verify_ssl,
        )

    def _check_preconditions(self) -> None:
        """Verifies kill-switch and cancellation flags prior to any outbound network operation."""
        if getattr(settings, "ENGINE_KILL_SWITCH", False):
            raise EngineKillSwitchActiveError("Engine kill-switch is active. All outbound network traffic blocked.")

        if self.cancel_token and self.cancel_token():
            raise AssessmentCancelledError("Assessment job cancellation requested. Outbound network traffic aborted.")

    async def _log_request(
        self,
        method: str,
        url: str,
        status_code: Optional[int],
        response_bytes: int,
        duration_ms: float,
        ip_address: Optional[str],
        headers: Mapping[str, str],
        error_message: Optional[str] = None,
    ) -> None:
        """Records the request execution details into the request_logs table with redacted secrets."""
        sanitized_url = redact_secrets_from_url(url)
        sanitized_headers = redact_secrets_from_headers(headers)

        if self.session_factory:
            try:
                async with self.session_factory() as session:
                    log_entry = RequestLog(
                        job_id=coerce_uuid(self.job_id),
                        assessment_id=coerce_uuid(self.assessment_id),
                        timestamp=datetime.now(timezone.utc),
                        method=method.upper(),
                        url=sanitized_url,
                        ip_address=ip_address,
                        status_code=status_code,
                        response_bytes=response_bytes,
                        duration_ms=duration_ms,
                        error_message=error_message,
                        headers=sanitized_headers,
                    )
                    session.add(log_entry)
                    await session.commit()
            except Exception as e:
                logger.warning(f"Failed to record request log to database: {e}")

    async def request(
        self,
        method: str,
        url: str,
        headers: Optional[Dict[str, str]] = None,
        content: Optional[bytes] = None,
        params: Optional[Dict[str, Any]] = None,
        timeout: Optional[float] = None,
        follow_redirects: bool = True,
    ) -> AuditedResponse:
        """
        Executes a security-audited HTTP request following all perimeter controls.
        """
        self._check_preconditions()

        # Concurrency & Budget Guards
        await self.resource_mgr.check_and_increment_budget(self.job_id)

        job_sem: Optional[asyncio.Semaphore] = None
        if self.job_id:
            job_sem = await self.resource_mgr.get_job_semaphore(self.job_id)

        # Acquire Global & Job Concurrency Locks
        async with self.resource_mgr.global_semaphore:
            if job_sem:
                async with job_sem:
                    return await self._execute_request_chain(
                        method=method,
                        initial_url=url,
                        user_headers=headers or {},
                        content=content,
                        params=params,
                        custom_timeout=timeout,
                        follow_redirects=follow_redirects,
                    )
            else:
                return await self._execute_request_chain(
                    method=method,
                    initial_url=url,
                    user_headers=headers or {},
                    content=content,
                    params=params,
                    custom_timeout=timeout,
                    follow_redirects=follow_redirects,
                )

    async def _execute_request_chain(
        self,
        method: str,
        initial_url: str,
        user_headers: Dict[str, str],
        content: Optional[bytes],
        params: Optional[Dict[str, Any]],
        custom_timeout: Optional[float],
        follow_redirects: bool = True,
    ) -> AuditedResponse:
        """Handles manual redirect progression, scope validation, size caps, and timing."""
        current_url = initial_url
        redirect_history: List[str] = []
        redirect_chain: List[Tuple[int, str]] = []
        visited_urls: Set[str] = set()

        effective_connect_timeout = custom_timeout or self.connect_timeout
        effective_read_timeout = custom_timeout or self.read_timeout
        client_timeout = httpx.Timeout(
            connect=effective_connect_timeout,
            read=effective_read_timeout,
            write=effective_connect_timeout,
            pool=effective_connect_timeout,
        )

        overall_start = time.monotonic()
        hop_count = 0

        async with httpx.AsyncClient(
            transport=self.transport,
            timeout=client_timeout,
            follow_redirects=False,
        ) as client:

            while True:
                self._check_preconditions()

                # Parse URL
                try:
                    parsed = urlsplit(current_url)
                except Exception as e:
                    raise NetworkSecurityError(f"Malformed URL '{current_url}': {e}") from e

                if parsed.scheme.lower() not in ("http", "https"):
                    raise NetworkSecurityError(f"Unsupported scheme '{parsed.scheme}'. Only HTTP/HTTPS permitted.")

                hostname = parsed.hostname or ""
                if not hostname:
                    raise NetworkSecurityError(f"Missing hostname in URL '{current_url}'")

                # Initial Scope Validation
                if hop_count == 0 and self.scope_checker:
                    if not self.scope_checker(hostname):
                        raise OutOfScopeException(f"Target host '{hostname}' is outside authorized assessment scope.")

                # Per-target Rate Limiting
                target_limiter = await self.resource_mgr.get_target_limiter(hostname)
                await target_limiter.acquire()

                # Set Standard Headers
                req_headers = {
                    "User-Agent": self.user_agent,
                    "Accept": "*/*",
                    "Accept-Encoding": "gzip, deflate",
                    **user_headers,
                }

                hop_start = time.monotonic()
                error_msg: Optional[str] = None
                status_code: Optional[int] = None
                body_bytes = b""
                resp_headers_dict: Dict[str, str] = {}

                try:
                    # Stream request to enforce header and response size caps
                    req = client.build_request(
                        method=method if hop_count == 0 else "GET",
                        url=current_url,
                        headers=req_headers,
                        content=content if hop_count == 0 else None,
                        params=params if hop_count == 0 else None,
                    )

                    response = await client.send(req, stream=True)
                    status_code = response.status_code
                    resp_headers_dict = dict(response.headers)
                    redirect_chain.append((status_code, current_url))

                    # Enforce Maximum Header Size
                    header_bytes_total = sum(len(k) + len(v) + 4 for k, v in response.headers.raw)
                    if header_bytes_total > self.max_header_bytes:
                        await response.aclose()
                        raise OversizedHeaderError(
                            f"Response headers ({header_bytes_total} bytes) exceeded maximum permitted cap of "
                            f"{self.max_header_bytes} bytes."
                        )

                    # Stream Response Body with Byte Cap and Decompression Bomb Guard
                    chunks: List[bytes] = []
                    total_bytes = 0
                    decompression_bomb_cap = min(
                        self.max_response_bytes,
                        getattr(settings, "ENGINE_MAX_DECOMPRESSED_SIZE_BYTES", 10 * 1024 * 1024),
                    )

                    async for chunk in response.aiter_bytes():
                        total_bytes += len(chunk)
                        if total_bytes > decompression_bomb_cap:
                            await response.aclose()
                            raise OversizedResponseError(
                                f"Decompression bomb or oversized payload detected ({total_bytes} bytes). "
                                f"Capped at {decompression_bomb_cap} bytes (exceeded maximum permitted cap)."
                            )
                        chunks.append(chunk)

                    body_bytes = b"".join(chunks)
                    await response.aclose()

                except (httpx.ConnectTimeout, httpx.ReadTimeout, asyncio.TimeoutError) as te:
                    error_msg = f"Network timeout while contacting '{current_url}': {te}"
                    hop_duration = (time.monotonic() - hop_start) * 1000.0
                    await self._log_request(
                        method=method,
                        url=current_url,
                        status_code=None,
                        response_bytes=0,
                        duration_ms=hop_duration,
                        ip_address=self.network_backend.last_connected_ip,
                        headers=req_headers,
                        error_message=error_msg,
                    )
                    raise TimeoutError(error_msg) from te

                except Exception as exc:
                    hop_duration = (time.monotonic() - hop_start) * 1000.0
                    await self._log_request(
                        method=method,
                        url=current_url,
                        status_code=status_code,
                        response_bytes=len(body_bytes),
                        duration_ms=hop_duration,
                        ip_address=self.network_backend.last_connected_ip,
                        headers=req_headers,
                        error_message=str(exc),
                    )
                    raise

                hop_duration = (time.monotonic() - hop_start) * 1000.0
                await self._log_request(
                    method=method,
                    url=current_url,
                    status_code=status_code,
                    response_bytes=len(body_bytes),
                    duration_ms=hop_duration,
                    ip_address=self.network_backend.last_connected_ip,
                    headers=req_headers,
                )

                # Check Redirects
                if status_code in (301, 302, 303, 307, 308):
                    location = resp_headers_dict.get("location")
                    if not location or not follow_redirects:
                        # Redirect without Location header or redirects disabled, return as terminal response
                        break

                    redirect_url = urljoin(current_url, location)
                    redirect_history.append(redirect_url)
                    hop_count += 1

                    if hop_count > self.max_redirects:
                        raise TooManyRedirectsError(
                            f"Exceeded maximum permitted redirect limit of {self.max_redirects} hops."
                        )

                    # Cyclical Redirect Loop Detection
                    if redirect_url in visited_urls:
                        raise RedirectLoopError(f"Cyclical redirect loop detected for URL '{redirect_url}'.")
                    visited_urls.add(redirect_url)

                    # Scope Re-Validation on Redirect Hop
                    try:
                        redir_parsed = urlsplit(redirect_url)
                        redir_host = redir_parsed.hostname or ""
                    except Exception:
                        break

                    if self.scope_checker and not self.scope_checker(redir_host):
                        # Cross-scope redirect detected: Record observation and DO NOT follow
                        logger.warning(
                            f"Cross-scope redirect detected: '{current_url}' -> '{redirect_url}'. Halting redirect chain."
                        )
                        obs = CrossScopeRedirectObservation(
                            source_url=current_url,
                            target_url=redirect_url,
                            status_code=status_code,
                            hostname=redir_host,
                            is_in_scope=False,
                            requires_authorization=True,
                        )
                        total_duration = (time.monotonic() - overall_start) * 1000.0
                        return AuditedResponse(
                            status_code=status_code,
                            headers=resp_headers_dict,
                            content=body_bytes,
                            text=body_bytes.decode("utf-8", errors="replace"),
                            url=current_url,
                            initial_url=initial_url,
                            connected_ip=self.network_backend.last_connected_ip,
                            duration_ms=total_duration,
                            redirect_history=redirect_history,
                            cross_scope_redirect=obs,
                            redirect_chain=redirect_chain,
                        )

                    # Proceed to next redirect hop
                    current_url = redirect_url
                    continue

                # Terminal non-redirect response
                break

        total_duration = (time.monotonic() - overall_start) * 1000.0
        return AuditedResponse(
            status_code=status_code or 0,
            headers=resp_headers_dict,
            content=body_bytes,
            text=body_bytes.decode("utf-8", errors="replace"),
            url=current_url,
            initial_url=initial_url,
            connected_ip=self.network_backend.last_connected_ip,
            duration_ms=total_duration,
            redirect_history=redirect_history,
            redirect_chain=redirect_chain,
        )

    # Convenience HTTP methods
    async def get(self, url: str, follow_redirects: bool = True, **kwargs: Any) -> AuditedResponse:
        return await self.request("GET", url, follow_redirects=follow_redirects, **kwargs)

    async def head(self, url: str, follow_redirects: bool = True, **kwargs: Any) -> AuditedResponse:
        return await self.request("HEAD", url, follow_redirects=follow_redirects, **kwargs)

    async def post(self, url: str, follow_redirects: bool = True, **kwargs: Any) -> AuditedResponse:
        return await self.request("POST", url, follow_redirects=follow_redirects, **kwargs)

    async def open_tls_stream(
        self,
        host: str,
        port: int = 443,
        timeout: Optional[float] = None,
        ssl_context: Optional[ssl.SSLContext] = None,
    ) -> Tuple[asyncio.StreamReader, asyncio.StreamWriter, str, Any]:
        """
        Audited TLS connection method on the E3 client.
        Enforces SSRF boundary check, scope checking, rate limiting, budget accounting,
        and kill-switch / cancellation preconditions.
        """
        self._check_preconditions()

        if self.scope_checker and not self.scope_checker(host):
            raise OutOfScopeException(f"Target host '{host}' is outside authorized assessment scope.")

        # Concurrency & Budget Guards
        await self.resource_mgr.check_and_increment_budget(self.job_id)

        target_limiter = await self.resource_mgr.get_target_limiter(host)
        await target_limiter.acquire()

        # Resolve host and validate against SSRF
        if self.pinned_ip:
            target_ip = self.pinned_ip
            ip_obj = ipaddress.ip_address(target_ip)
            is_allowed, reason, _ = validate_ip_address(
                ip_obj, self.allowed_lab_scopes, hostname=host
            )
            if not is_allowed:
                raise SSRFBlockedError(f"Pinned IP '{target_ip}' rejected: {reason}")
        else:
            ips = self.dns_resolver(host, port)
            if not ips:
                raise SSRFBlockedError(f"DNS resolution yielded no IPs for '{host}'")
            for ip_str in ips:
                ip_obj = ipaddress.ip_address(ip_str)
                is_allowed, reason, _ = validate_ip_address(
                    ip_obj, self.allowed_lab_scopes, hostname=host
                )
                if not is_allowed:
                    raise SSRFBlockedError(
                        f"SSRF violation: Host '{host}' resolved to restricted address '{ip_str}': {reason}"
                    )
            target_ip = ips[0]

        ctx = ssl_context or ssl.create_default_context()
        effective_timeout = timeout or self.connect_timeout

        hop_start = time.monotonic()
        try:
            reader, writer = await asyncio.wait_for(
                asyncio.open_connection(
                    host=target_ip,
                    port=port,
                    ssl=ctx,
                    server_hostname=host,
                ),
                timeout=effective_timeout,
            )
            ssl_object = writer.get_extra_info("ssl_object")
            duration_ms = (time.monotonic() - hop_start) * 1000.0
            await self._log_request(
                method="TLS_CONNECT",
                url=f"tls://{host}:{port}",
                status_code=None,
                response_bytes=0,
                duration_ms=duration_ms,
                ip_address=target_ip,
                headers={"server_hostname": host, "port": str(port)},
            )
            return reader, writer, target_ip, ssl_object
        except Exception as exc:
            duration_ms = (time.monotonic() - hop_start) * 1000.0
            await self._log_request(
                method="TLS_CONNECT",
                url=f"tls://{host}:{port}",
                status_code=None,
                response_bytes=0,
                duration_ms=duration_ms,
                ip_address=target_ip,
                headers={"server_hostname": host, "port": str(port)},
                error_message=str(exc),
            )
            raise

    async def open_tcp_stream(
        self,
        host: str,
        port: int,
        timeout: Optional[float] = None,
    ) -> Tuple[asyncio.StreamReader, asyncio.StreamWriter, str]:
        """
        Audited plain TCP connection method on the E3 client.
        Enforces SSRF boundary check, scope checking, rate limiting, budget accounting,
        and kill-switch / cancellation preconditions.
        """
        self._check_preconditions()

        if self.scope_checker and not self.scope_checker(host):
            raise OutOfScopeException(f"Target host '{host}' is outside authorized assessment scope.")

        # Concurrency & Budget Guards
        await self.resource_mgr.check_and_increment_budget(self.job_id)

        target_limiter = await self.resource_mgr.get_target_limiter(host)
        await target_limiter.acquire()

        # Resolve host and validate against SSRF
        if self.pinned_ip:
            target_ip = self.pinned_ip
            ip_obj = ipaddress.ip_address(target_ip)
            is_allowed, reason, _ = validate_ip_address(
                ip_obj, self.allowed_lab_scopes, hostname=host
            )
            if not is_allowed:
                raise SSRFBlockedError(f"Pinned IP '{target_ip}' rejected: {reason}")
        else:
            ips = self.dns_resolver(host, port)
            if not ips:
                raise SSRFBlockedError(f"DNS resolution yielded no IPs for '{host}'")
            for ip_str in ips:
                ip_obj = ipaddress.ip_address(ip_str)
                is_allowed, reason, _ = validate_ip_address(
                    ip_obj, self.allowed_lab_scopes, hostname=host
                )
                if not is_allowed:
                    raise SSRFBlockedError(
                        f"SSRF violation: Host '{host}' resolved to restricted address '{ip_str}': {reason}"
                    )
            target_ip = ips[0]

        effective_timeout = timeout or self.connect_timeout
        hop_start = time.monotonic()
        try:
            reader, writer = await asyncio.wait_for(
                asyncio.open_connection(host=target_ip, port=port),
                timeout=effective_timeout,
            )
            duration_ms = (time.monotonic() - hop_start) * 1000.0
            await self._log_request(
                method="TCP_CONNECT",
                url=f"tcp://{host}:{port}",
                status_code=None,
                response_bytes=0,
                duration_ms=duration_ms,
                ip_address=target_ip,
                headers={"port": str(port)},
            )
            return reader, writer, target_ip
        except Exception as exc:
            duration_ms = (time.monotonic() - hop_start) * 1000.0
            await self._log_request(
                method="TCP_CONNECT",
                url=f"tcp://{host}:{port}",
                status_code=None,
                response_bytes=0,
                duration_ms=duration_ms,
                ip_address=target_ip,
                headers={"port": str(port)},
                error_message=str(exc),
            )
            raise

    async def probe_tcp_port(
        self,
        host: str,
        port: int,
        timeout: float = 3.0,
        banner_timeout: float = 1.5,
    ) -> Tuple[str, Optional[str]]:
        """
        Probes a single TCP port using plain connect check (no SYN scanning, no UDP).
        Returns: (status, banner) where status is "OPEN", "CLOSED", or "FILTERED".
        """
        try:
            reader, writer, _ = await self.open_tcp_stream(host, port, timeout=timeout)
        except (SSRFBlockedError, OutOfScopeException):
            raise
        except (asyncio.TimeoutError, TimeoutError):
            return "FILTERED", None
        except (ConnectionRefusedError, OSError):
            return "CLOSED", None
        except Exception:
            return "CLOSED", None

        # Connected successfully -> port is OPEN
        banner: Optional[str] = None
        try:
            data = await asyncio.wait_for(reader.read(1024), timeout=banner_timeout)
            if data:
                banner = data.decode("utf-8", errors="replace").strip()
        except Exception:
            banner = None
        finally:
            writer.close()
            try:
                await writer.wait_closed()
            except Exception:  # nosec B110 - writer cleanup exception non-fatal
                pass

        # If no greeting banner and port is a web port, attempt benign HEAD / request to get Server header
        if not banner and port in (80, 443, 8000, 8080, 8443, 8888):
            try:
                scheme = "https" if port in (443, 8443) else "http"
                url = f"{scheme}://{host}:{port}/"
                resp = await self.head(url, timeout=timeout)
                server_hdr = resp.headers.get("server")
                if server_hdr:
                    banner = f"HTTP Server: {server_hdr}"
            except Exception:  # nosec B110 - benign banner probe failure
                pass

        return "OPEN", banner

    async def get_certificate_info(
        self,
        host: str,
        port: int = 443,
        ssl_context: Optional[ssl.SSLContext] = None,
        timeout: Optional[float] = None,
    ) -> CertificateInfo:
        """
        Retrieves and parses the peer TLS certificate with full cryptographic analysis.
        Inspects validity dates, expiration, hostname match, chain validity,
        self-signed status, weak signature algorithm, and key size.
        """
        chain_valid = False
        chain_error: Optional[str] = None
        der_bytes: Optional[bytes] = None

        # 1. Attempt handshake with verified context to assess chain validity
        verify_ctx = ssl_context or ssl.create_default_context()
        try:
            _, writer, _, ssl_obj = await self.open_tls_stream(
                host=host, port=port, timeout=timeout, ssl_context=verify_ctx
            )
            chain_valid = True
            if ssl_obj:
                der_bytes = ssl_obj.getpeercert(binary_form=True)
            writer.close()
            try:
                await writer.wait_closed()
            except Exception as close_exc:
                logger.debug(f"Writer wait_closed failed: {close_exc}")
        except (ssl.SSLCertVerificationError, ssl.SSLError) as ssl_err:
            chain_valid = False
            chain_error = str(ssl_err)

        # 2. If chain verification failed or didn't yield DER, connect unverified to retrieve peer certificate
        if not der_bytes:
            unverified_ctx = ssl.create_default_context()
            unverified_ctx.check_hostname = False
            unverified_ctx.verify_mode = ssl.CERT_NONE
            _, writer, _, ssl_obj = await self.open_tls_stream(
                host=host, port=port, timeout=timeout, ssl_context=unverified_ctx
            )
            if ssl_obj:
                der_bytes = ssl_obj.getpeercert(binary_form=True)
            writer.close()
            try:
                await writer.wait_closed()
            except Exception as close_exc:
                logger.debug(f"Unverified writer wait_closed failed: {close_exc}")

        if not der_bytes:
            raise NetworkSecurityError(f"Could not retrieve TLS peer certificate for '{host}:{port}'")

        # 3. Parse X.509 certificate using cryptography
        cert = x509.load_der_x509_certificate(der_bytes)
        now = datetime.now(timezone.utc)
        not_before = cert.not_valid_before_utc
        not_after = cert.not_valid_after_utc

        days_until_expiry = (not_after - now).total_seconds() / 86400.0
        is_expired = days_until_expiry < 0
        is_expiring_soon_14 = 0 <= days_until_expiry <= 14.0
        is_expiring_soon_30 = 14.0 < days_until_expiry <= 30.0

        is_self_signed = (cert.issuer == cert.subject)

        # SAN & Hostname match
        san_list: List[str] = []
        try:
            san_ext = cert.extensions.get_extension_for_oid(x509.ExtensionOID.SUBJECT_ALTERNATIVE_NAME)
            san_val = san_ext.value
            if isinstance(san_val, x509.SubjectAlternativeName):
                dns_names = [str(n) for n in san_val.get_values_for_type(x509.DNSName)]
                ip_names = [str(ip) for ip in san_val.get_values_for_type(x509.IPAddress)]
                san_list = dns_names + ip_names
        except Exception as san_exc:
            logger.debug(f"SAN extraction failed: {san_exc}")

        cn_vals = cert.subject.get_attributes_for_oid(x509.NameOID.COMMON_NAME)
        common_name: Optional[str] = None
        if cn_vals:
            raw_cn = cn_vals[0].value
            common_name = (
                raw_cn.decode("utf-8", errors="replace")
                if isinstance(raw_cn, bytes)
                else str(raw_cn)
            )
        hostname_matches = matches_hostname(host, san_list, common_name)

        # Signature algorithm
        sig_algo_name = ""
        if cert.signature_hash_algorithm:
            sig_algo_name = cert.signature_hash_algorithm.name.lower()
        else:
            sig_algo_name = getattr(cert.signature_algorithm_oid, "_name", "").lower()
        is_weak_signature = any(w in sig_algo_name for w in ("md5", "md2", "sha1"))

        # Public key size
        pub_key = cert.public_key()
        if isinstance(pub_key, rsa.RSAPublicKey):
            public_key_type = "RSA"
            key_size = pub_key.key_size
            is_weak_key_size = key_size < 2048
        elif isinstance(pub_key, ec.EllipticCurvePublicKey):
            public_key_type = "EC"
            key_size = pub_key.curve.key_size
            is_weak_key_size = key_size < 224
        else:
            public_key_type = pub_key.__class__.__name__
            key_size = getattr(pub_key, "key_size", 2048)
            is_weak_key_size = key_size < 2048

        return CertificateInfo(
            subject=cert.subject.rfc4514_string(),
            issuer=cert.issuer.rfc4514_string(),
            serial_number=format(cert.serial_number, "X"),
            not_before=not_before,
            not_after=not_after,
            days_until_expiry=days_until_expiry,
            is_expired=is_expired,
            is_expiring_soon_14=is_expiring_soon_14,
            is_expiring_soon_30=is_expiring_soon_30,
            is_self_signed=is_self_signed,
            hostname_matches=hostname_matches,
            san_list=san_list,
            signature_algorithm=sig_algo_name or "unknown",
            is_weak_signature=is_weak_signature,
            public_key_type=public_key_type,
            key_size=key_size,
            is_weak_key_size=is_weak_key_size,
            chain_valid=chain_valid,
            chain_error=chain_error,
            raw_der=der_bytes,
        )

    async def test_tls_version(
        self,
        host: str,
        port: int = 443,
        version: ssl.TLSVersion = ssl.TLSVersion.TLSv1_2,
        timeout: Optional[float] = None,
    ) -> Optional[str]:
        """
        Conducts an ordinary TLS handshake pinned strictly to the requested TLS version.
        Returns the negotiated protocol string if accepted by the server, or None if rejected.
        """
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        try:
            ctx.minimum_version = version
            ctx.maximum_version = version
        except (ValueError, AttributeError):
            return None

        try:
            ctx.set_ciphers("DEFAULT:@SECLEVEL=0")
        except Exception as san_exc:
            logger.debug(f"SAN extraction failed: {san_exc}")

        try:
            _, writer, _, ssl_obj = await self.open_tls_stream(
                host=host,
                port=port,
                timeout=timeout,
                ssl_context=ctx,
            )
            negotiated: Optional[str] = None
            if ssl_obj:
                negotiated = ssl_obj.version()
            writer.close()
            try:
                await writer.wait_closed()
            except Exception as close_exc:
                logger.debug(f"Unverified writer wait_closed failed: {close_exc}")
            return negotiated
        except (ssl.SSLError, ConnectionResetError, TimeoutError, OSError, EOFError):
            return None


# ==============================================================================
# 6. TCP and TLS Handshake Helpers (Using Validated-IP Rules for E5 / E7)
# ==============================================================================


async def open_audited_tcp_stream(
    host: str,
    port: int,
    timeout: float = 5.0,
    allowed_lab_scopes: Optional[Sequence[str]] = None,
    dns_resolver: Optional[DNSResolverType] = None,
) -> Tuple[asyncio.StreamReader, asyncio.StreamWriter, str]:
    """
    Audited TCP connection helper for port and protocol fingerprinting (E5).
    Re-resolves host, validates ALL returned addresses against SSRF rules,
    and connects directly to the validated IP.
    """
    if getattr(settings, "ENGINE_KILL_SWITCH", False):
        raise EngineKillSwitchActiveError("Engine kill-switch is active. TCP connections blocked.")

    resolver = dns_resolver or default_dns_resolver
    ips = resolver(host, port)
    if not ips:
        raise SSRFBlockedError(f"DNS resolution yielded no IPs for '{host}'")

    lab_scopes = allowed_lab_scopes or settings.ALLOWED_LAB_SCOPES
    for ip_str in ips:
        ip_obj = ipaddress.ip_address(ip_str)
        is_allowed, reason, _ = validate_ip_address(ip_obj, lab_scopes, hostname=host)
        if not is_allowed:
            raise SSRFBlockedError(f"Host '{host}' resolved to restricted IP '{ip_str}': {reason}")

    connected_ip = ips[0]
    logger.debug(f"Opening audited TCP stream to {connected_ip}:{port} (host: {host})")

    coro = asyncio.open_connection(host=connected_ip, port=port)
    reader, writer = await asyncio.wait_for(coro, timeout=timeout)
    return reader, writer, connected_ip


async def open_audited_tls_stream(
    host: str,
    port: int = 443,
    timeout: float = 5.0,
    ssl_context: Optional[ssl.SSLContext] = None,
    allowed_lab_scopes: Optional[Sequence[str]] = None,
    dns_resolver: Optional[DNSResolverType] = None,
) -> Tuple[asyncio.StreamReader, asyncio.StreamWriter, str, Any]:
    """
    Audited TLS connection helper for certificate and cipher inspection (E7).
    Connects to the SSRF-validated IP while sending `server_hostname=host` for SNI.
    """
    if getattr(settings, "ENGINE_KILL_SWITCH", False):
        raise EngineKillSwitchActiveError("Engine kill-switch is active. TLS connections blocked.")

    resolver = dns_resolver or default_dns_resolver
    ips = resolver(host, port)
    if not ips:
        raise SSRFBlockedError(f"DNS resolution yielded no IPs for '{host}'")

    lab_scopes = allowed_lab_scopes or settings.ALLOWED_LAB_SCOPES
    for ip_str in ips:
        ip_obj = ipaddress.ip_address(ip_str)
        is_allowed, reason, _ = validate_ip_address(ip_obj, lab_scopes, hostname=host)
        if not is_allowed:
            raise SSRFBlockedError(f"Host '{host}' resolved to restricted IP '{ip_str}': {reason}")

    connected_ip = ips[0]
    ctx = ssl_context or ssl.create_default_context()

    coro = asyncio.open_connection(
        host=connected_ip,
        port=port,
        ssl=ctx,
        server_hostname=host,
    )
    reader, writer = await asyncio.wait_for(coro, timeout=timeout)
    ssl_object = writer.get_extra_info("ssl_object")
    return reader, writer, connected_ip, ssl_object
