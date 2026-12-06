"""
CORS Configuration Check Plugin.

Observes Access-Control-Allow-Origin (ACAO) and Access-Control-Allow-Credentials (ACAC)
headers on the main HTTPS root response (GET /).

Findings:
  - ACAO: *  AND  ACAC: true  →  HIGH  "CORS Wildcard with Credentials"   (CVSS 8.1)
  - ACAO: *  alone            →  MEDIUM "CORS Wildcard Origin"             (CVSS 5.3)

This plugin observes headers on a plain GET request only.
It does NOT send an Origin header, does NOT attempt cross-origin exploitation,
and does NOT make more than one request.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

from backend.app.engine.net import AuditedNetworkClient
from backend.app.engine.plugins.base import (
    BaseCheckPlugin,
    CheckObservation,
    FindingDraft,
    resolve_target_url,
)

logger = logging.getLogger("reconshield.engine.plugins.cors_check")


class CorsCheckPlugin(BaseCheckPlugin):
    """
    Evaluates CORS response headers for dangerous wildcard configurations.

    Issues ONE GET request to https://<host>/ and inspects
    Access-Control-Allow-Origin and Access-Control-Allow-Credentials.
    No Origin injection, no exploit attempts.
    """

    name: str = "cors_check"
    description: str = (
        "Observes CORS response headers for wildcard origin or wildcard-with-credentials "
        "misconfigurations that enable cross-origin data theft."
    )
    category: str = "ACCESS_CONTROL"

    async def _execute(self, target: str, client: AuditedNetworkClient) -> CheckObservation:
        host, url = resolve_target_url(target)
        resp = await client.get(url, follow_redirects=True, timeout=10.0)

        hdr: Dict[str, str] = {k.lower(): v for k, v in resp.headers.items()}

        acao: Optional[str] = hdr.get("access-control-allow-origin")
        acac: Optional[str] = hdr.get("access-control-allow-credentials")

        evidence: Dict[str, Any] = {
            "url": str(resp.url),
            "status_code": resp.status_code,
            "access-control-allow-origin": acao,
            "access-control-allow-credentials": acac,
        }

        findings: List[FindingDraft] = []

        is_wildcard = acao is not None and acao.strip() == "*"
        credentials_true = acac is not None and acac.strip().lower() == "true"

        if is_wildcard and credentials_true:
            findings.append(FindingDraft(
                title="CORS Wildcard Origin with Credentials Allowed",
                severity="HIGH",
                description=(
                    "The server responds with 'Access-Control-Allow-Origin: *' and "
                    "'Access-Control-Allow-Credentials: true'.  This combination allows any "
                    "malicious website to make credentialed cross-origin requests (cookies, "
                    "HTTP auth) and read the response, enabling cross-site data theft.  "
                    "Note: browsers block this combination per the Fetch specification, but "
                    "some custom HTTP clients or server misconfigurations may still be exploitable."
                ),
                confidence="CONFIRMED",
                cvss_score=8.1,
                cwe="CWE-942",
                evidence=evidence,
                remediation=[
                    "Never combine 'Access-Control-Allow-Origin: *' with "
                    "'Access-Control-Allow-Credentials: true'.  "
                    "Reflect only specific, whitelisted origins when credentials are needed."
                ],
            ))
        elif is_wildcard:
            findings.append(FindingDraft(
                title="CORS Wildcard Origin Allowed",
                severity="MEDIUM",
                description=(
                    "The server responds with 'Access-Control-Allow-Origin: *', permitting "
                    "any cross-origin JavaScript to read responses to same-origin requests "
                    "(without credentials).  For public APIs this may be intentional; for "
                    "authenticated endpoints it may allow information disclosure."
                ),
                confidence="CONFIRMED",
                cvss_score=5.3,
                cwe="CWE-942",
                evidence=evidence,
                remediation=[
                    "Restrict Access-Control-Allow-Origin to a specific, trusted origin or "
                    "list of origins rather than using the wildcard '*'."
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
