from datetime import datetime, timezone
import re
from typing import Any, Dict, List, Optional
from urllib.parse import urlsplit

from backend.app.engine.net import AuditedNetworkClient
from backend.app.engine.plugins.base import (
    BaseCheckPlugin,
    CheckObservation,
    FindingDraft,
    extract_target_host,
)


class HstsPlugin(BaseCheckPlugin):
    """
    Evaluates HTTP Strict Transport Security (HSTS) implementation on HTTPS responses:
    - Presence of 'Strict-Transport-Security' header
    - Parsed 'max-age' value (recommends >= 15552000 / 180 days; flags max-age=0)
    - Presence of 'includeSubDomains' directive
    - Presence of 'preload' directive
    """

    name: str = "hsts_inspection"
    description: str = "Audits Strict-Transport-Security (HSTS) header presence and directive configuration."
    category: str = "HTTP_HEADERS"

    async def _execute(self, target: str, client: AuditedNetworkClient) -> CheckObservation:
        clean_target = target.strip()
        if clean_target.startswith("https://"):
            https_url = clean_target
            host = urlsplit(clean_target).hostname or clean_target
        elif clean_target.startswith("http://"):
            parsed = urlsplit(clean_target)
            host = parsed.hostname or clean_target
            port = parsed.port
            https_url = f"https://{host}:{port}/" if port and port != 80 else f"https://{host}/"
        else:
            host = extract_target_host(clean_target)
            https_url = f"https://{host}/"

        resp = await client.get(https_url, follow_redirects=True, timeout=10.0)

        # Look up Strict-Transport-Security header (case-insensitive)
        hsts_header: Optional[str] = None
        for k, v in resp.headers.items():
            if k.lower() == "strict-transport-security":
                hsts_header = v.strip()
                break

        now_iso = datetime.now(timezone.utc).isoformat()
        evidence: Dict[str, Any] = {
            "url": str(resp.url),
            "header_present": hsts_header is not None,
            "header_value": hsts_header,
            "max_age": None,
            "includeSubDomains": False,
            "preload": False,
            "timestamp": now_iso,
        }

        findings: List[FindingDraft] = []

        if not hsts_header:
            findings.append(
                FindingDraft(
                    title="Missing Strict-Transport-Security (HSTS) Header",
                    severity="MEDIUM",
                    description=(
                        f"The server at '{resp.url}' did not return a Strict-Transport-Security header. "
                        "Without HSTS, clients may communicate over unencrypted HTTP upon initial connection, "
                        "allowing attackers to execute SSL-stripping and man-in-the-middle attacks."
                    ),
                    confidence="CONFIRMED",
                    cvss_score=5.3,
                    evidence=evidence,
                    cwe="CWE-523",
                    remediation=[
                        "Enable HTTP Strict Transport Security by adding the following response header: "
                        "'Strict-Transport-Security: max-age=31536000; includeSubDomains; preload'."
                    ],
                )
            )
        else:
            # Parse HSTS directives
            # Example: "max-age=31536000; includeSubDomains; preload"
            tokens = [t.strip() for t in hsts_header.split(";")]
            max_age_val: Optional[int] = None
            include_subdomains = False
            preload = False

            for token in tokens:
                token_lower = token.lower()
                if token_lower.startswith("max-age"):
                    match = re.match(r"^max-age\s*=\s*(\d+)", token_lower)
                    if match:
                        try:
                            max_age_val = int(match.group(1))
                        except ValueError:
                            max_age_val = None
                elif token_lower == "includesubdomains":  # nosec: B105
                    include_subdomains = True
                elif token_lower == "preload":  # nosec: B105
                    preload = True

            evidence["max_age"] = max_age_val
            evidence["includeSubDomains"] = include_subdomains
            evidence["preload"] = preload

            if max_age_val is None:
                findings.append(
                    FindingDraft(
                        title="Malformed HSTS max-age Directive",
                        severity="MEDIUM",
                        description=f"Strict-Transport-Security header '{hsts_header}' lacks a valid numeric max-age parameter.",
                        confidence="CONFIRMED",
                        cvss_score=4.3,
                        evidence=evidence,
                        cwe="CWE-523",
                        remediation=["Specify a numeric max-age in seconds, e.g. max-age=31536000."],
                    )
                )
            elif max_age_val == 0:
                findings.append(
                    FindingDraft(
                        title="HSTS Header Has max-age Set to Zero",
                        severity="MEDIUM",
                        description=(
                            "Strict-Transport-Security max-age is set to 0. This immediately expires and disables HSTS caching, "
                            "negating transport layer protection."
                        ),
                        confidence="CONFIRMED",
                        cvss_score=5.0,
                        evidence=evidence,
                        cwe="CWE-523",
                        remediation=["Set max-age to at least 15552000 (180 days) or 31536000 (1 year)."],
                    )
                )
            elif max_age_val < 15552000:
                findings.append(
                    FindingDraft(
                        title="HSTS Header Has Short max-age Duration",
                        severity="LOW",
                        description=(
                            f"Strict-Transport-Security max-age is {max_age_val} seconds ({round(max_age_val / 86400, 1)} days), "
                            "which is less than the recommended minimum duration of 15,552,000 seconds (180 days)."
                        ),
                        confidence="CONFIRMED",
                        cvss_score=3.1,
                        evidence=evidence,
                        cwe="CWE-523",
                        remediation=["Increase HSTS max-age to at least 31536000 seconds (1 year)."],
                    )
                )

            # Preload consistency
            if preload and (max_age_val is None or max_age_val < 31536000 or not include_subdomains):
                findings.append(
                    FindingDraft(
                        title="Incomplete HSTS Preload Configuration",
                        severity="LOW",
                        description=(
                            "HSTS header specifies 'preload' but fails browser preload list requirements: "
                            "must have max-age >= 31536000 and include the 'includeSubDomains' directive."
                        ),
                        confidence="CONFIRMED",
                        cvss_score=2.6,
                        evidence=evidence,
                        cwe="CWE-523",
                        remediation=[
                            "Configure header as: 'Strict-Transport-Security: max-age=31536000; includeSubDomains; preload'."
                        ],
                    )
                )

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
