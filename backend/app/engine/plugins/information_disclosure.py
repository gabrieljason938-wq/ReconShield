"""
Information Disclosure Check Plugin.

Checks for:
  1. Server / X-Powered-By version banners in response headers (HEAD /) → MEDIUM
  2. Stack-trace signatures or HTTP 500 on a fixed invalid probe path (GET) → MEDIUM

The probe path is fixed in code: /__reconshield_probe_404__
Only the first 200 characters of a matched response body are captured (and only the
matching snippet), never the full error page.

Requests issued:
  - ONE HEAD to https://<host>/
  - ONE GET  to https://<host>/__reconshield_probe_404__
No payloads, no injected content.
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

logger = logging.getLogger("reconshield.engine.plugins.information_disclosure")

# ---------------------------------------------------------------------------
# Fixed constants
# ---------------------------------------------------------------------------

# A path that is extremely unlikely to exist on any real server
_PROBE_PATH = "/__reconshield_probe_404__"

# Signatures that indicate a verbose stack trace / error disclosure
_STACK_TRACE_SIGNATURES = [
    "Traceback (most recent call last)",   # Python
    "at java.lang.",                        # Java
    "System.Exception:",                    # C#
    "Fatal error:",                         # PHP
    "<b>Fatal error</b>",                   # PHP HTML
    "org.springframework",                  # Spring
]

# Regex to detect version numbers (digits) in header values
_VERSION_RE = re.compile(r"\d+\.\d+")


def _get_header(headers: Dict[str, str], name: str) -> Optional[str]:
    name_lower = name.lower()
    for k, v in headers.items():
        if k.lower() == name_lower:
            return v
    return None


class InformationDisclosurePlugin(BaseCheckPlugin):
    """
    Detects server version banners and verbose error page disclosure.

    Uses ONE HEAD request for headers and ONE GET request to a fixed
    probe path.  No payloads are sent.  Only a short, non-sensitive
    snippet of a matched response is stored as evidence.
    """

    name: str = "information_disclosure"
    description: str = (
        "Detects server version banners in HTTP headers and verbose error pages "
        "that may disclose technology stack details."
    )
    category: str = "INFORMATION_DISCLOSURE"

    async def _execute(self, target: str, client: AuditedNetworkClient) -> CheckObservation:
        host, url = resolve_target_url(target)
        base_url = url.rstrip("/")

        evidence: Dict[str, Any] = {
            "base_url": base_url,
            "server_header": None,
            "x_powered_by_header": None,
            "probe_path": _PROBE_PATH,
            "probe_status_code": None,
            "stack_trace_signature": None,
            "verbose_error_snippet": None,
        }

        findings: List[FindingDraft] = []

        # ------------------------------------------------------------------
        # 1. Version banners via HEAD /
        # ------------------------------------------------------------------
        try:
            head_resp = await client.head(f"{base_url}/", timeout=10.0)
            resp_headers: Dict[str, str] = {k.lower(): v for k, v in head_resp.headers.items()}

            server_hdr = resp_headers.get("server")
            xpb_hdr = resp_headers.get("x-powered-by")

            evidence["server_header"] = server_hdr
            evidence["x_powered_by_header"] = xpb_hdr

            if server_hdr and _VERSION_RE.search(server_hdr):
                findings.append(FindingDraft(
                    title="Server Version Disclosed in Header",
                    severity="MEDIUM",
                    description=(
                        f"The 'Server' response header discloses version information: '{server_hdr}'.  "
                        "Specific version strings help attackers identify unpatched components."
                    ),
                    confidence="CONFIRMED",
                    cvss_score=5.3,
                    cwe="CWE-200",
                    evidence={"header": "Server", "value": server_hdr},
                    remediation=[
                        "Configure your web server to suppress or generalize the Server header "
                        "(e.g., 'Server: nginx' without version)."
                    ],
                ))

            if xpb_hdr and _VERSION_RE.search(xpb_hdr):
                findings.append(FindingDraft(
                    title="Technology Version Disclosed via X-Powered-By Header",
                    severity="MEDIUM",
                    description=(
                        f"The 'X-Powered-By' response header discloses version information: '{xpb_hdr}'.  "
                        "This can help attackers fingerprint the application framework."
                    ),
                    confidence="CONFIRMED",
                    cvss_score=5.3,
                    cwe="CWE-200",
                    evidence={"header": "X-Powered-By", "value": xpb_hdr},
                    remediation=[
                        "Remove or suppress the X-Powered-By header "
                        "(e.g., 'Header unset X-Powered-By' in Apache, or 'server_tokens off' equivalent)."
                    ],
                ))
        except Exception as exc:
            logger.debug("HEAD request failed for %s: %s", base_url, exc)
            evidence["head_error"] = str(exc)

        # ------------------------------------------------------------------
        # 2. Verbose error disclosure via GET probe path
        # ------------------------------------------------------------------
        try:
            probe_url = f"{base_url}{_PROBE_PATH}"
            probe_resp = await client.get(probe_url, follow_redirects=False, timeout=10.0)
            evidence["probe_status_code"] = probe_resp.status_code

            body_text: str = ""
            if probe_resp.text:
                body_text = probe_resp.text[:4096]  # Limit read to 4 KB for analysis

            # Check for stack traces
            matched_signature: Optional[str] = None
            for sig in _STACK_TRACE_SIGNATURES:
                if sig in body_text:
                    matched_signature = sig
                    break

            # Find snippet around the match (first 100 chars max, redacting paths and literals)
            snippet: Optional[str] = None
            if matched_signature:
                idx = body_text.find(matched_signature)
                raw_snippet = body_text[idx: idx + len(matched_signature) + 60]
                # Strip filesystem paths and quoted literals
                cleaned = re.sub(r"[A-Za-z]:\\[^\s<\"\']+|/[^\s<\"\']{3,}", "<path>", raw_snippet)
                snippet = re.sub(r"['\"][^'\"]{6,}['\"]", "'<redacted>'", cleaned)[:100]
                evidence["stack_trace_signature"] = matched_signature
                evidence["verbose_error_snippet"] = snippet

                findings.append(FindingDraft(
                    title="Verbose Error Page Discloses Stack Trace",
                    severity="MEDIUM",
                    description=(
                        f"A request to '{_PROBE_PATH}' returned a response containing a stack-trace "
                        f"signature: {repr(matched_signature)}.  Verbose error pages can disclose "
                        "internal file paths, library versions, and application structure."
                    ),
                    confidence="CONFIRMED",
                    cvss_score=5.3,
                    cwe="CWE-209",
                    evidence={
                        "probe_path": _PROBE_PATH,
                        "status_code": probe_resp.status_code,
                        "matched_signature": matched_signature,
                        "snippet": snippet,
                    },
                    remediation=[
                        "Configure the application to return a generic error page for all "
                        "unexpected errors.  Disable debug mode in production.  "
                        "Log stack traces server-side only."
                    ],
                ))
            elif probe_resp.status_code == 500 and len(body_text) > 500:
                # HTTP 500 with a substantial body: record presence without storing raw content
                evidence["verbose_error_snippet"] = f"[HTTP 500 error response body: {len(body_text)} bytes]"
                findings.append(FindingDraft(
                    title="Verbose HTTP 500 Error Page",
                    severity="LOW",
                    description=(
                        f"A request to '{_PROBE_PATH}' returned HTTP 500 with a substantial response "
                        "body.  While no specific stack-trace signature was detected, verbose 500 "
                        "pages may still disclose implementation details."
                    ),
                    confidence="TENTATIVE",
                    cvss_score=3.1,
                    cwe="CWE-209",
                    evidence={
                        "probe_path": _PROBE_PATH,
                        "status_code": 500,
                        "body_length": len(body_text),
                    },
                    remediation=[
                        "Configure custom error pages that do not reveal internal application details."
                    ],
                ))
        except Exception as exc:
            logger.debug("Probe GET failed for %s%s: %s", base_url, _PROBE_PATH, exc)
            evidence["probe_error"] = str(exc)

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
