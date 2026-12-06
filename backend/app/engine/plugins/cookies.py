"""
Cookie Security Check Plugin.

Evaluates Set-Cookie response headers on the main HTTPS response for:
  - Missing Secure flag    (MEDIUM)
  - Missing HttpOnly flag  (MEDIUM)
  - Missing / Lax SameSite (LOW)

Cookie values are NEVER stored in evidence — only cookie names and flag presence.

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

logger = logging.getLogger("reconshield.engine.plugins.cookies")

# Regex to extract the cookie name (everything before the first '=')
_COOKIE_NAME_RE = re.compile(r"^\s*([^=\s;]+)")


def _parse_cookie_flags(raw: str) -> Dict[str, Any]:
    """
    Parses a raw Set-Cookie header value.

    Returns a dict with:
        name        – cookie name (str)
        secure      – bool
        httponly    – bool
        samesite    – str or None ("Strict", "Lax", "None", or None if absent)
    Cookie value is intentionally NOT returned.
    """
    parts = [p.strip() for p in raw.split(";")]
    name_match = _COOKIE_NAME_RE.match(parts[0])
    name = name_match.group(1) if name_match else "<unknown>"

    secure = False
    httponly = False
    samesite: Optional[str] = None

    for attr in parts[1:]:
        attr_lower = attr.lower()
        if attr_lower == "secure":
            secure = True
        elif attr_lower == "httponly":
            httponly = True
        elif attr_lower.startswith("samesite"):
            if "=" in attr:
                samesite = attr.split("=", 1)[1].strip().capitalize()
            else:
                samesite = "Strict"  # bare "SameSite" treated as Strict per spec

    return {
        "name": name,
        "secure": secure,
        "httponly": httponly,
        "samesite": samesite,
    }


class CookieSecurityPlugin(BaseCheckPlugin):
    """
    Evaluates Set-Cookie response headers for missing security attributes.

    Sends ONE GET request; inspects response Set-Cookie headers.
    Cookie values are redacted from all evidence.
    """

    name: str = "cookie_security"
    description: str = (
        "Audits Set-Cookie response headers for missing Secure, HttpOnly, and SameSite attributes."
    )
    category: str = "HTTP_HEADERS"

    async def _execute(self, target: str, client: AuditedNetworkClient) -> CheckObservation:
        host, url = resolve_target_url(target)
        resp = await client.get(url, follow_redirects=True, timeout=10.0)

        # Collect all Set-Cookie headers (httpx may fold multi-value headers)
        set_cookie_headers: List[str] = []
        for k, v in resp.headers.items():
            if k.lower() == "set-cookie":
                set_cookie_headers.append(v)

        evidence: Dict[str, Any] = {
            "url": str(resp.url),
            "status_code": resp.status_code,
            "cookies_found": len(set_cookie_headers),
            # cookie values are redacted; only names and flags are stored
            "cookies": [],
        }

        findings: List[FindingDraft] = []

        if not set_cookie_headers:
            # No cookies set — nothing to check; treat as PASS
            return CheckObservation(
                plugin_name=self.name,
                target=host,
                status="PASS",
                passed=True,
                confidence="CONFIRMED",
                evidence=evidence,
                findings=[],
            )

        for raw in set_cookie_headers:
            info = _parse_cookie_flags(raw)
            evidence["cookies"].append({
                "name": info["name"],
                "secure": info["secure"],
                "httponly": info["httponly"],
                "samesite": info["samesite"],
                # value intentionally omitted
            })

            if not info["secure"]:
                findings.append(FindingDraft(
                    title=f"Cookie '{info['name']}' Missing Secure Flag",
                    severity="MEDIUM",
                    description=(
                        f"The cookie '{info['name']}' is set without the Secure attribute.  "
                        "Without Secure, the cookie may be transmitted over unencrypted HTTP "
                        "connections, exposing session tokens to network interception."
                    ),
                    confidence="CONFIRMED",
                    cvss_score=5.3,
                    cwe="CWE-614",
                    evidence={"cookie_name": info["name"], "secure": False},
                    remediation=[
                        f"Set the Secure attribute on the '{info['name']}' cookie: "
                        f"Set-Cookie: {info['name']}=<value>; Secure; ..."
                    ],
                ))

            if not info["httponly"]:
                findings.append(FindingDraft(
                    title=f"Cookie '{info['name']}' Missing HttpOnly Flag",
                    severity="MEDIUM",
                    description=(
                        f"The cookie '{info['name']}' is set without the HttpOnly attribute.  "
                        "Without HttpOnly, the cookie is accessible via JavaScript "
                        "(document.cookie), making it vulnerable to theft via XSS attacks."
                    ),
                    confidence="CONFIRMED",
                    cvss_score=5.3,
                    cwe="CWE-1004",
                    evidence={"cookie_name": info["name"], "httponly": False},
                    remediation=[
                        f"Set the HttpOnly attribute on the '{info['name']}' cookie: "
                        f"Set-Cookie: {info['name']}=<value>; HttpOnly; ..."
                    ],
                ))

            if info["samesite"] is None or info["samesite"].lower() == "none":
                findings.append(FindingDraft(
                    title=f"Cookie '{info['name']}' Missing or Permissive SameSite Attribute",
                    severity="LOW",
                    description=(
                        f"The cookie '{info['name']}' "
                        f"{'has SameSite=None' if info['samesite'] and info['samesite'].lower() == 'none' else 'is missing the SameSite attribute'}. "
                        "Without SameSite=Strict or SameSite=Lax, the cookie is sent on "
                        "cross-site requests, increasing CSRF risk."
                    ),
                    confidence="CONFIRMED",
                    cvss_score=3.1,
                    cwe="CWE-352",
                    evidence={"cookie_name": info["name"], "samesite": info["samesite"]},
                    remediation=[
                        f"Set SameSite=Lax or SameSite=Strict on the '{info['name']}' cookie."
                    ],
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
