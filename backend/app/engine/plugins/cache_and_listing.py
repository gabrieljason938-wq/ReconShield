"""
Cache Control & Directory Listing Check Plugin.

Checks the main HTTPS root response (GET /) for:
  1. Missing Cache-Control header                        → LOW
  2. HTML page with forms/session-looking content
     but missing 'no-store' in Cache-Control            → INFO
  3. Directory listing indicators in response body       → MEDIUM

Requests issued: ONE GET to https://<host>/ — no payloads.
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

logger = logging.getLogger("reconshield.engine.plugins.cache_and_listing")

# ---------------------------------------------------------------------------
# Directory listing indicators
# ---------------------------------------------------------------------------

_DIR_LISTING_PATTERNS = [
    re.compile(r"<title>\s*Index of\s+", re.IGNORECASE),
    re.compile(r"<h1>\s*Index of\s+", re.IGNORECASE),
    re.compile(r"Parent Directory", re.IGNORECASE),
]

# Patterns that suggest an authenticated / session-based HTML page
_SESSION_PATTERNS = [
    re.compile(r'<form[^>]*>', re.IGNORECASE),
    re.compile(r'type=["\']?password["\']?', re.IGNORECASE),
    re.compile(r'(login|logout|dashboard|account|profile|settings)', re.IGNORECASE),
]


def _looks_like_app_page(body: str, content_type: str) -> bool:
    """Returns True if the response appears to be a session/app HTML page."""
    if "text/html" not in content_type.lower():
        return False
    for pattern in _SESSION_PATTERNS:
        if pattern.search(body):
            return True
    return False


def _find_dir_listing(body: str) -> Optional[str]:
    """Returns a short (≤100 char) snippet of a directory listing match, or None."""
    for pattern in _DIR_LISTING_PATTERNS:
        m = pattern.search(body)
        if m:
            start = max(0, m.start() - 10)
            end = min(len(body), m.end() + 60)
            return body[start:end]
    return None


class CacheAndListingPlugin(BaseCheckPlugin):
    """
    Checks Cache-Control headers and directory listing exposure.

    Issues ONE GET request to the target root URL.  No payloads.
    Evidence includes only Cache-Control header value, Content-Type,
    and a short (≤100 char) snippet of any directory listing match.
    """

    name: str = "cache_and_listing"
    description: str = (
        "Checks for missing Cache-Control headers and directory listing exposure "
        "on the target root URL."
    )
    category: str = "CONFIGURATION"

    async def _execute(self, target: str, client: AuditedNetworkClient) -> CheckObservation:
        host, url = resolve_target_url(target)
        resp = await client.get(url, follow_redirects=True, timeout=10.0)

        hdr: Dict[str, str] = {k.lower(): v for k, v in resp.headers.items()}

        cache_control: Optional[str] = hdr.get("cache-control")
        content_type: str = hdr.get("content-type", "")
        body_text: str = (resp.text or "")[:8192]  # Limit analysis to 8 KB

        evidence: Dict[str, Any] = {
            "url": str(resp.url),
            "status_code": resp.status_code,
            "cache_control": cache_control,
            "content_type": content_type,
            "directory_listing_snippet": None,
        }

        findings: List[FindingDraft] = []

        # ------------------------------------------------------------------
        # 1. Cache-Control header presence
        # ------------------------------------------------------------------
        if cache_control is None:
            findings.append(FindingDraft(
                title="Missing Cache-Control Header",
                severity="LOW",
                description=(
                    "The root page did not set a Cache-Control response header.  "
                    "Without explicit cache directives, browsers and proxies may cache "
                    "sensitive page content, which could be retrieved from browser history "
                    "or shared caches by unauthorized users."
                ),
                confidence="CONFIRMED",
                cvss_score=3.1,
                cwe="CWE-525",
                evidence={"header": "cache-control", "value": None},
                remediation=[
                    "Add 'Cache-Control: no-store, no-cache, must-revalidate' to responses "
                    "that contain authenticated or sensitive content."
                ],
            ))
        else:
            # 2. App page missing 'no-store'
            has_no_store = "no-store" in cache_control.lower()
            if not has_no_store and _looks_like_app_page(body_text, content_type):
                findings.append(FindingDraft(
                    title="Cache-Control Missing 'no-store' on Application Page",
                    severity="INFO",
                    description=(
                        f"The root page sets 'Cache-Control: {cache_control}' but does not "
                        "include 'no-store'.  The page appears to be an application page "
                        "(contains forms or session-related content).  Sensitive content may "
                        "be stored in browser caches."
                    ),
                    confidence="TENTATIVE",
                    cvss_score=None,
                    cwe="CWE-525",
                    evidence={"header": "cache-control", "value": cache_control, "no_store": False},
                    remediation=[
                        "For pages containing authenticated or sensitive content, include "
                        "'no-store' in the Cache-Control header: "
                        "'Cache-Control: no-store, no-cache, must-revalidate'."
                    ],
                ))

        # ------------------------------------------------------------------
        # 3. Directory listing detection
        # ------------------------------------------------------------------
        snippet = _find_dir_listing(body_text)
        if snippet:
            safe_snippet = snippet[:100]  # Store at most 100 chars
            evidence["directory_listing_snippet"] = safe_snippet
            findings.append(FindingDraft(
                title="Directory Listing Enabled",
                severity="MEDIUM",
                description=(
                    "The server is returning a directory listing for the root path.  "
                    "Directory listings expose the internal file and folder structure of "
                    "the web root, which may reveal configuration files, backup files, "
                    "and other sensitive resources."
                ),
                confidence="CONFIRMED",
                cvss_score=5.3,
                cwe="CWE-548",
                evidence={"snippet": safe_snippet, "url": str(resp.url)},
                remediation=[
                    "Disable directory listing in your web server configuration "
                    "(e.g., 'Options -Indexes' in Apache, or 'autoindex off' in Nginx)."
                ],
            ))

        if findings:
            non_info = [f for f in findings if f.severity != "INFO"]
            if non_info:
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
            findings=findings,
        )
