from datetime import datetime, timezone
import ssl
from typing import Any, Dict, List

from backend.app.engine.net import AuditedNetworkClient
from backend.app.engine.plugins.base import (
    BaseCheckPlugin,
    CheckObservation,
    FindingDraft,
    extract_target_host,
    extract_target_port,
)


class TlsProtocolPlugin(BaseCheckPlugin):
    """
    Evaluates server TLS protocol version support through single, ordinary handshakes.
    Identifies accepted protocol versions and flags deprecated protocols (TLS 1.0 and TLS 1.1)
    as security findings.
    Strictly avoids cipher-suite brute forcing and repeated handshake storms.
    """

    name: str = "tls_protocol_support"
    description: str = "Checks negotiated TLS protocol versions and flags deprecated TLS 1.0 / 1.1 support."
    category: str = "CRYPTOGRAPHY"

    async def _execute(self, target: str, client: AuditedNetworkClient) -> CheckObservation:
        host = extract_target_host(target)
        port = extract_target_port(target, default_port=443)

        observed_protocols: List[str] = []

        # 1. Probe deprecated TLS 1.0
        v1_0 = await client.test_tls_version(host=host, port=port, version=ssl.TLSVersion.TLSv1, timeout=5.0)
        if v1_0:
            observed_protocols.append(v1_0)

        # 2. Probe deprecated TLS 1.1
        v1_1 = await client.test_tls_version(host=host, port=port, version=ssl.TLSVersion.TLSv1_1, timeout=5.0)
        if v1_1:
            observed_protocols.append(v1_1)

        # 3. Probe standard modern TLS versions (single ordinary handshakes)
        v1_2 = await client.test_tls_version(host=host, port=port, version=ssl.TLSVersion.TLSv1_2, timeout=5.0)
        if v1_2:
            observed_protocols.append(v1_2)

        v1_3 = await client.test_tls_version(host=host, port=port, version=ssl.TLSVersion.TLSv1_3, timeout=5.0)
        if v1_3:
            observed_protocols.append(v1_3)

        now_iso = datetime.now(timezone.utc).isoformat()
        evidence: Dict[str, Any] = {
            "tls_1_0_supported": bool(v1_0),
            "tls_1_1_supported": bool(v1_1),
            "tls_1_2_supported": bool(v1_2),
            "tls_1_3_supported": bool(v1_3),
            "observed_protocols": observed_protocols,
            "timestamp": now_iso,
        }

        findings: List[FindingDraft] = []

        if v1_0:
            findings.append(
                FindingDraft(
                    title="Deprecated TLS 1.0 Protocol Supported",
                    severity="MEDIUM",
                    description=(
                        f"Server accepted a TLS 1.0 handshake on port {port}. "
                        "TLS 1.0 is deprecated (RFC 8996), lacks modern AEAD ciphers, and is vulnerable to "
                        "CBC chosen-plaintext vulnerabilities (BEAST, POODLE)."
                    ),
                    confidence="CONFIRMED",
                    cvss_score=5.3,
                    evidence=evidence,
                    cwe="CWE-326",
                    remediation=[
                        "Disable TLS 1.0 on all web servers, reverse proxies, and load balancers.",
                        "Configure TLS termination to require TLS 1.2 or TLS 1.3.",
                    ],
                )
            )

        if v1_1:
            findings.append(
                FindingDraft(
                    title="Deprecated TLS 1.1 Protocol Supported",
                    severity="MEDIUM",
                    description=(
                        f"Server accepted a TLS 1.1 handshake on port {port}. "
                        "TLS 1.1 is formally deprecated (RFC 8996) and does not support modern secure cipher suites."
                    ),
                    confidence="CONFIRMED",
                    cvss_score=5.3,
                    evidence=evidence,
                    cwe="CWE-326",
                    remediation=[
                        "Disable TLS 1.1 on all web servers and proxies.",
                        "Enforce TLS 1.2 and TLS 1.3 exclusively.",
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
