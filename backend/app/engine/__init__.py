"""
ReconShield Security Assessment Engine.

NON-INTRUSIVE & AUTHORIZED-ONLY SECURITY ASSESSMENT SUBSYSTEM:
- Audited network boundary (net.py)
- Pinned IP TLS & Anti-DNS Rebinding Transport
- Scope-bounded non-intrusive security checks
"""

from backend.app.engine.net import (
    AuditedNetworkClient,
    AuditedResponse,
    CertificateInfo,
    matches_hostname,
    NetworkSecurityError,
    SSRFBlockedError,
    DNSRebindingDetectedError,
    OutOfScopeRedirectError,
    TooManyRedirectsError,
    RedirectLoopError,
    OversizedResponseError,
    OversizedHeaderError,
    RateLimitExceededError,
    ConcurrencyLimitExceededError,
    RequestBudgetExceededError,
    EngineKillSwitchActiveError,
    AssessmentCancelledError,
    open_audited_tcp_stream,
    open_audited_tls_stream,
)

__all__ = [
    "AuditedNetworkClient",
    "AuditedResponse",
    "CertificateInfo",
    "matches_hostname",
    "NetworkSecurityError",
    "SSRFBlockedError",
    "DNSRebindingDetectedError",
    "OutOfScopeRedirectError",
    "TooManyRedirectsError",
    "RedirectLoopError",
    "OversizedResponseError",
    "OversizedHeaderError",
    "RateLimitExceededError",
    "ConcurrencyLimitExceededError",
    "RequestBudgetExceededError",
    "EngineKillSwitchActiveError",
    "AssessmentCancelledError",
    "open_audited_tcp_stream",
    "open_audited_tls_stream",
]
