"""
Security Headers Check Plugin.

Checks the following headers on the main HTTPS response (GET /):
  - Content-Security-Policy      (absent=HIGH; unsafe-inline/eval/wildcard=MEDIUM)
  - X-Frame-Options / frame-ancestors in CSP  (absent=MEDIUM)
  - X-Content-Type-Options       (absent or not 'nosniff'=LOW)
  - Referrer-Policy              (absent=LOW)
  - Permissions-Policy           (absent=INFO)
  - Cross-Origin-Opener-Policy   (absent=LOW)
  - Cross-Origin-Resource-Policy (absent=INFO)

Requests issued: ONE GET to https://<host>/ — no payloads, no mutations.
"""

from __future__ import annotations

import logging
import re
from typing import Any, Dict, List, Optional

from backend.app.engine.net import AuditedNetworkClient
from backend.app.engine.plugins.base import (
    BaseCheckPlugin,
    CheckObservation,
    FindingDraft,
    resolve_target_url,
)

logger = logging.getLogger("reconshield.engine.plugins.security_headers")

# ---------------------------------------------------------------------------
# Header check specifications
# ---------------------------------------------------------------------------

_CSP_UNSAFE_PATTERN = re.compile(
    r"'unsafe-inline'|'unsafe-eval'|\*",
    re.IGNORECASE,
)


def _get_header(headers: Dict[str, str], name: str) -> Optional[str]:
    """Case-insensitive header lookup."""
    name_lower = name.lower()
    for k, v in headers.items():
        if k.lower() == name_lower:
            return v
    return None


class SecurityHeadersPlugin(BaseCheckPlugin):
    """
    Evaluates security-relevant HTTP response headers.

    Sends ONE GET request to the target root URL.  No request bodies,
    no payloads, no Origin injection.
    """

    name: str = "security_headers"
    description: str = (
        "Audits security-relevant HTTP response headers for absence or weak configuration."
    )
    category: str = "HTTP_HEADERS"

    async def _execute(self, target: str, client: AuditedNetworkClient) -> CheckObservation:
        host, url = resolve_target_url(target)
        resp = await client.get(url, follow_redirects=True, timeout=10.0)

        # Collect all headers as a plain dict (lowercase keys)
        hdr: Dict[str, str] = {k.lower(): v for k, v in resp.headers.items()}

        evidence: Dict[str, Any] = {
            "url": str(resp.url),
            "status_code": resp.status_code,
            "headers_observed": {
                "content-security-policy": hdr.get("content-security-policy"),
                "x-frame-options": hdr.get("x-frame-options"),
                "x-content-type-options": hdr.get("x-content-type-options"),
                "referrer-policy": hdr.get("referrer-policy"),
                "permissions-policy": hdr.get("permissions-policy"),
                "cross-origin-opener-policy": hdr.get("cross-origin-opener-policy"),
                "cross-origin-resource-policy": hdr.get("cross-origin-resource-policy"),
            },
        }

        findings: List[FindingDraft] = []

        # ------------------------------------------------------------------
        # 1. Content-Security-Policy
        # ------------------------------------------------------------------
        csp = hdr.get("content-security-policy")
        if csp is None:
            findings.append(FindingDraft(
                title="Missing Content-Security-Policy Header",
                severity="HIGH",
                description=(
                    "The Content-Security-Policy header is absent.  Without CSP, browsers "
                    "do not restrict which origins may load scripts, styles, and other resources, "
                    "significantly increasing the risk of cross-site scripting (XSS) attacks."
                ),
                confidence="CONFIRMED",
                cvss_score=6.1,
                cwe="CWE-693",
                evidence={"header": "content-security-policy", "value": None},
                remediation=[
                    "Add a Content-Security-Policy header.  "
                    "Recommended starting policy: "
                    "\"default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self';\""
                ],
            ))
        else:
            unsafe_matches = _CSP_UNSAFE_PATTERN.findall(csp)
            if unsafe_matches:
                findings.append(FindingDraft(
                    title="Weak Content-Security-Policy Directive",
                    severity="MEDIUM",
                    description=(
                        f"The Content-Security-Policy header contains potentially unsafe directives: "
                        f"{', '.join(repr(m) for m in unsafe_matches)}.  "
                        f"'unsafe-inline', 'unsafe-eval', and wildcard (*) sources weaken XSS protection."
                    ),
                    confidence="CONFIRMED",
                    cvss_score=4.3,
                    cwe="CWE-693",
                    evidence={"header": "content-security-policy", "value": csp, "unsafe_directives": unsafe_matches},
                    remediation=[
                        "Remove 'unsafe-inline', 'unsafe-eval', and wildcard (*) from CSP directives.  "
                        "Use nonces or hashes for inline scripts instead."
                    ],
                ))

        # ------------------------------------------------------------------
        # 2. Clickjacking protection: X-Frame-Options or frame-ancestors in CSP
        # ------------------------------------------------------------------
        xfo = hdr.get("x-frame-options")
        frame_ancestors_in_csp = csp is not None and "frame-ancestors" in csp.lower()
        if xfo is None and not frame_ancestors_in_csp:
            findings.append(FindingDraft(
                title="Missing Clickjacking Protection (X-Frame-Options / frame-ancestors)",
                severity="MEDIUM",
                description=(
                    "Neither the X-Frame-Options header nor a CSP frame-ancestors directive is set.  "
                    "Without clickjacking protection, the page can be embedded in an <iframe> on a "
                    "malicious site."
                ),
                confidence="CONFIRMED",
                cvss_score=4.3,
                cwe="CWE-1021",
                evidence={"x-frame-options": None, "csp_frame_ancestors": False},
                remediation=[
                    "Add 'X-Frame-Options: SAMEORIGIN' or include "
                    "'frame-ancestors \\'self\\'' in your Content-Security-Policy."
                ],
            ))

        # ------------------------------------------------------------------
        # 3. X-Content-Type-Options
        # ------------------------------------------------------------------
        xcto = hdr.get("x-content-type-options")
        if xcto is None or xcto.strip().lower() != "nosniff":
            findings.append(FindingDraft(
                title="Missing or Weak X-Content-Type-Options Header",
                severity="LOW",
                description=(
                    f"X-Content-Type-Options is {'absent' if xcto is None else repr(xcto)} "
                    f"(expected 'nosniff').  Browsers may MIME-sniff responses, allowing "
                    f"content-type confusion attacks."
                ),
                confidence="CONFIRMED",
                cvss_score=3.1,
                cwe="CWE-693",
                evidence={"header": "x-content-type-options", "value": xcto},
                remediation=["Set the header: 'X-Content-Type-Options: nosniff'"],
            ))

        # ------------------------------------------------------------------
        # 4. Referrer-Policy
        # ------------------------------------------------------------------
        rp = hdr.get("referrer-policy")
        if rp is None:
            findings.append(FindingDraft(
                title="Missing Referrer-Policy Header",
                severity="LOW",
                description=(
                    "The Referrer-Policy header is absent.  Browsers default to sending the full "
                    "referrer URL to third-party destinations, potentially leaking sensitive path "
                    "or query parameters."
                ),
                confidence="CONFIRMED",
                cvss_score=3.1,
                cwe="CWE-116",
                evidence={"header": "referrer-policy", "value": None},
                remediation=["Set the header: 'Referrer-Policy: strict-origin-when-cross-origin'"],
            ))

        # ------------------------------------------------------------------
        # 5. Permissions-Policy
        # ------------------------------------------------------------------
        pp = hdr.get("permissions-policy")
        if pp is None:
            findings.append(FindingDraft(
                title="Missing Permissions-Policy Header",
                severity="INFO",
                description=(
                    "The Permissions-Policy header is absent.  This header allows sites to "
                    "selectively disable browser features (camera, microphone, geolocation, etc.) "
                    "that the application does not use."
                ),
                confidence="CONFIRMED",
                cvss_score=None,
                cwe="CWE-693",
                evidence={"header": "permissions-policy", "value": None},
                remediation=[
                    "Add 'Permissions-Policy: geolocation=(), camera=(), microphone=()' "
                    "(restricting features your application does not need)."
                ],
            ))

        # ------------------------------------------------------------------
        # 6. Cross-Origin-Opener-Policy
        # ------------------------------------------------------------------
        coop = hdr.get("cross-origin-opener-policy")
        if coop is None:
            findings.append(FindingDraft(
                title="Missing Cross-Origin-Opener-Policy Header",
                severity="LOW",
                description=(
                    "The Cross-Origin-Opener-Policy header is absent.  Without COOP, cross-origin "
                    "pages may gain access to this page's window handle, enabling cross-site "
                    "information leaks and attacks such as Spectre-based side-channel exploits."
                ),
                confidence="CONFIRMED",
                cvss_score=3.1,
                cwe="CWE-346",
                evidence={"header": "cross-origin-opener-policy", "value": None},
                remediation=["Set the header: 'Cross-Origin-Opener-Policy: same-origin'"],
            ))

        # ------------------------------------------------------------------
        # 7. Cross-Origin-Resource-Policy
        # ------------------------------------------------------------------
        corp = hdr.get("cross-origin-resource-policy")
        if corp is None:
            findings.append(FindingDraft(
                title="Missing Cross-Origin-Resource-Policy Header",
                severity="INFO",
                description=(
                    "The Cross-Origin-Resource-Policy header is absent.  Without CORP, resources "
                    "served by this origin can be embedded by cross-origin pages."
                ),
                confidence="CONFIRMED",
                cvss_score=None,
                cwe="CWE-346",
                evidence={"header": "cross-origin-resource-policy", "value": None},
                remediation=["Set the header: 'Cross-Origin-Resource-Policy: same-origin'"],
            ))

        if findings:
            return CheckObservation(
                plugin_name=self.name,
                target=host,
                status="FINDING",
                passed=False,
                confidence="CONFIRMED",
                evidence=evidence,
                findings=findings,
            )

        return CheckObservation(
            plugin_name=self.name,
            target=host,
            status="PASS",
            passed=True,
            confidence="CONFIRMED",
            evidence=evidence,
            findings=[],
        )
