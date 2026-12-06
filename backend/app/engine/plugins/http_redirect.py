from datetime import datetime, timezone
from typing import Any, Dict, List
from urllib.parse import urlsplit

from backend.app.engine.net import AuditedNetworkClient
from backend.app.engine.plugins.base import (
    BaseCheckPlugin,
    CheckObservation,
    FindingDraft,
    extract_target_host,
)


class HttpToHttpsRedirectPlugin(BaseCheckPlugin):
    """
    Checks whether plain HTTP (port 80 / http://) redirects to HTTPS with a permanent redirect (301 or 308).
    Flags a finding if plain HTTP content is served without redirect or uses a non-permanent redirect.
    """

    name: str = "http_to_https_redirect"
    description: str = "Verifies HTTP to HTTPS permanent redirection."
    category: str = "TRANSPORT_SECURITY"

    async def _execute(self, target: str, client: AuditedNetworkClient) -> CheckObservation:
        # Determine appropriate HTTP URL to probe
        clean_target = target.strip()
        if clean_target.startswith("http://"):
            http_url = clean_target
            host = urlsplit(clean_target).hostname or clean_target
        elif clean_target.startswith("https://"):
            parsed = urlsplit(clean_target)
            host = parsed.hostname or clean_target
            http_url = f"http://{host}/"
        else:
            host = extract_target_host(clean_target)
            http_url = f"http://{host}/"

        # Probe HTTP endpoint without following redirects (to inspect first hop)
        resp = await client.get(http_url, follow_redirects=False, timeout=10.0)
        status_code = resp.status_code
        location = resp.headers.get("location") or resp.headers.get("Location")

        now_iso = datetime.now(timezone.utc).isoformat()
        evidence: Dict[str, Any] = {
            "target_url": http_url,
            "status_code": status_code,
            "location_header": location,
            "headers": dict(resp.headers),
            "timestamp": now_iso,
        }

        findings: List[FindingDraft] = []

        if status_code in (301, 308):
            if location and location.lower().startswith("https://"):
                # Clean permanent upgrade to HTTPS
                evidence["permanent"] = True
                evidence["redirects_to_https"] = True
                return CheckObservation(
                    plugin_name=self.name,
                    target=host,
                    status="PASS",
                    passed=True,
                    confidence="CONFIRMED",
                    evidence=evidence,
                    findings=[],
                )
            else:
                # Redirects, but not to HTTPS
                findings.append(
                    FindingDraft(
                        title="Plain HTTP Redirects to Insecure HTTP URL",
                        severity="MEDIUM",
                        description=(
                            f"HTTP endpoint '{http_url}' responded with HTTP {status_code} "
                            f"redirecting to non-HTTPS location '{location}'."
                        ),
                        confidence="CONFIRMED",
                        cvss_score=5.3,
                        evidence=evidence,
                        cwe="CWE-319",
                        remediation=[
                            "Update the web server configuration to redirect all plain HTTP traffic to an https:// URL."
                        ],
                    )
                )
        elif status_code in (302, 303, 307):
            if location and location.lower().startswith("https://"):
                findings.append(
                    FindingDraft(
                        title="Non-Permanent HTTP to HTTPS Redirect",
                        severity="LOW",
                        description=(
                            f"HTTP endpoint '{http_url}' redirected to HTTPS with temporary status code "
                            f"{status_code}. Best practice requires a permanent redirect (301 Moved Permanently or 308 Permanent Redirect)."
                        ),
                        confidence="CONFIRMED",
                        cvss_score=3.7,
                        evidence=evidence,
                        cwe="CWE-319",
                        remediation=[
                            "Change HTTP to HTTPS redirect status code to 301 Moved Permanently or 308 Permanent Redirect."
                        ],
                    )
                )
            else:
                findings.append(
                    FindingDraft(
                        title="Plain HTTP Content Served Without HTTPS Redirect",
                        severity="MEDIUM",
                        description=(
                            f"HTTP endpoint '{http_url}' responded with temporary redirect {status_code} "
                            f"to non-HTTPS location '{location}'."
                        ),
                        confidence="CONFIRMED",
                        cvss_score=5.3,
                        evidence=evidence,
                        cwe="CWE-319",
                        remediation=[
                            "Configure web server to permanently redirect all HTTP traffic to HTTPS."
                        ],
                    )
                )
        else:
            # Plain HTTP content served (e.g. 200 OK) without redirect
            findings.append(
                FindingDraft(
                    title="Plain HTTP Content Served Without HTTPS Redirect",
                    severity="MEDIUM",
                    description=(
                        f"Web server serves plain HTTP content directly (HTTP {status_code}) without "
                        "redirecting clients to HTTPS. Cleartext communications are vulnerable to eavesdropping and manipulation."
                    ),
                    confidence="CONFIRMED",
                    cvss_score=5.3,
                    evidence=evidence,
                    cwe="CWE-319",
                    remediation=[
                        "Configure web server to redirect all HTTP requests on port 80 to HTTPS on port 443 with a 301 status code.",
                        "Enforce strict HTTPS-only transport security across the application perimeter.",
                    ],
                )
            )

        return CheckObservation(
            plugin_name=self.name,
            target=host,
            status="FINDING",
            passed=False,
            confidence="CONFIRMED",
            evidence=evidence,
            findings=findings,
        )
