from datetime import datetime, timezone
import ssl
from typing import Any, Dict, List, Optional

from backend.app.engine.net import AuditedNetworkClient
from backend.app.engine.plugins.base import (
    BaseCheckPlugin,
    CheckObservation,
    FindingDraft,
    extract_target_host,
    extract_target_port,
)


class TlsCertificatePlugin(BaseCheckPlugin):
    """
    Inspects target TLS certificate:
    - Validity period and days until expiry (expired, expiring within 14 and 30 days)
    - Hostname match against SANs / Common Name
    - Chain validity and trust status
    - Self-signed detection
    - Weak signature algorithm detection (e.g., MD5, SHA-1)
    - Public key size (e.g., RSA < 2048 bits, EC < 224 bits)
    """

    name: str = "tls_certificate"
    description: str = "Evaluates TLS certificate validity, expiration, trust chain, and cryptographic strength."
    category: str = "CRYPTOGRAPHY"

    def __init__(self, custom_ssl_context: Optional[ssl.SSLContext] = None) -> None:
        self.custom_ssl_context = custom_ssl_context

    async def _execute(self, target: str, client: AuditedNetworkClient) -> CheckObservation:
        host = extract_target_host(target)
        port = extract_target_port(target, default_port=443)

        # Retrieve and parse peer certificate using AuditedNetworkClient
        cert_info = await client.get_certificate_info(
            host=host,
            port=port,
            ssl_context=self.custom_ssl_context,
            timeout=10.0,
        )

        now_iso = datetime.now(timezone.utc).isoformat()
        evidence: Dict[str, Any] = {
            "subject": cert_info.subject,
            "issuer": cert_info.issuer,
            "serial_number": cert_info.serial_number,
            "notBefore": cert_info.not_before.isoformat(),
            "notAfter": cert_info.not_after.isoformat(),
            "days_until_expiry": round(cert_info.days_until_expiry, 2),
            "is_expired": cert_info.is_expired,
            "is_self_signed": cert_info.is_self_signed,
            "hostname_matches": cert_info.hostname_matches,
            "san_list": cert_info.san_list,
            "chain_valid": cert_info.chain_valid,
            "chain_error": cert_info.chain_error,
            "signature_algorithm": cert_info.signature_algorithm,
            "is_weak_signature": cert_info.is_weak_signature,
            "public_key_type": cert_info.public_key_type,
            "key_size": cert_info.key_size,
            "is_weak_key_size": cert_info.is_weak_key_size,
            "timestamp": now_iso,
        }

        findings: List[FindingDraft] = []

        # 1. Expired certificate
        if cert_info.is_expired:
            findings.append(
                FindingDraft(
                    title="TLS Certificate Expired",
                    severity="HIGH",
                    description=(
                        f"TLS certificate for '{host}' expired on {cert_info.not_after.isoformat()} "
                        f"({abs(cert_info.days_until_expiry):.1f} days ago). Browsers will display security warnings "
                        "and block secure connections."
                    ),
                    confidence="CONFIRMED",
                    cvss_score=7.5,
                    evidence=evidence,
                    cwe="CWE-298",
                    remediation=[
                        "Renew and deploy a valid TLS certificate from a recognized Certificate Authority immediately."
                    ],
                )
            )
        # 2. Expiring soon: within 14 days
        elif cert_info.is_expiring_soon_14:
            findings.append(
                FindingDraft(
                    title="TLS Certificate Expiring Soon (Within 14 Days)",
                    severity="MEDIUM",
                    description=(
                        f"TLS certificate for '{host}' will expire in {cert_info.days_until_expiry:.1f} days "
                        f"on {cert_info.not_after.isoformat()}."
                    ),
                    confidence="CONFIRMED",
                    cvss_score=5.0,
                    evidence=evidence,
                    cwe="CWE-298",
                    remediation=[
                        "Renew TLS certificate before the expiration date to prevent service disruption."
                    ],
                )
            )
        # 3. Expiring soon: within 30 days
        elif cert_info.is_expiring_soon_30:
            findings.append(
                FindingDraft(
                    title="TLS Certificate Expiring Soon (Within 30 Days)",
                    severity="LOW",
                    description=(
                        f"TLS certificate for '{host}' will expire in {cert_info.days_until_expiry:.1f} days "
                        f"on {cert_info.not_after.isoformat()}."
                    ),
                    confidence="CONFIRMED",
                    cvss_score=3.5,
                    evidence=evidence,
                    cwe="CWE-298",
                    remediation=[
                        "Schedule certificate renewal through automated ACME/Certbot procedures."
                    ],
                )
            )

        # 4. Hostname mismatch
        if not cert_info.hostname_matches:
            findings.append(
                FindingDraft(
                    title="TLS Certificate Hostname Mismatch",
                    severity="HIGH",
                    description=(
                        f"TLS certificate SAN entries {cert_info.san_list} and Subject '{cert_info.subject}' "
                        f"do not match the target host '{host}'. Clients will reject the connection as untrusted."
                    ),
                    confidence="CONFIRMED",
                    cvss_score=7.4,
                    evidence=evidence,
                    cwe="CWE-297",
                    remediation=[
                        f"Reissue the certificate including '{host}' in the Subject Alternative Name (SAN) extension."
                    ],
                )
            )

        # 5. Self-signed or untrusted chain
        if cert_info.is_self_signed:
            findings.append(
                FindingDraft(
                    title="Self-Signed TLS Certificate",
                    severity="HIGH",
                    description=(
                        f"TLS certificate for '{host}' is self-signed (Issuer: {cert_info.issuer}) and not trusted "
                        "by standard browser and operating system trust stores."
                    ),
                    confidence="CONFIRMED",
                    cvss_score=7.4,
                    evidence=evidence,
                    cwe="CWE-295",
                    remediation=[
                        "Replace self-signed certificate with one issued by a trusted public Certificate Authority (e.g. Let's Encrypt)."
                    ],
                )
            )
        elif not cert_info.chain_valid:
            findings.append(
                FindingDraft(
                    title="TLS Certificate Chain Untrusted",
                    severity="HIGH",
                    description=(
                        f"Certificate chain validation failed for '{host}': "
                        f"{cert_info.chain_error or 'Untrusted root authority or incomplete intermediate chain'}."
                    ),
                    confidence="CONFIRMED",
                    cvss_score=7.4,
                    evidence=evidence,
                    cwe="CWE-295",
                    remediation=[
                        "Ensure the complete certificate chain including intermediate CA certificates is served by the web server."
                    ],
                )
            )

        # 6. Weak signature algorithm
        if cert_info.is_weak_signature:
            findings.append(
                FindingDraft(
                    title="Weak TLS Certificate Signature Algorithm",
                    severity="HIGH",
                    description=(
                        f"TLS certificate uses weak signature algorithm '{cert_info.signature_algorithm}'. "
                        "Legacy algorithms (MD5, SHA-1) are susceptible to practical collision attacks."
                    ),
                    confidence="CONFIRMED",
                    cvss_score=7.5,
                    evidence=evidence,
                    cwe="CWE-327",
                    remediation=[
                        "Reissue certificate using SHA-256 or stronger hash algorithm (e.g. ECDSA with SHA-384 or RSA-SHA256)."
                    ],
                )
            )

        # 7. Weak key size
        if cert_info.is_weak_key_size:
            findings.append(
                FindingDraft(
                    title="Weak TLS Public Key Size",
                    severity="MEDIUM",
                    description=(
                        f"TLS public key size ({cert_info.key_size} bits for {cert_info.public_key_type}) "
                        "is below the industry minimum recommended size (2048 bits for RSA, 224 bits for EC)."
                    ),
                    confidence="CONFIRMED",
                    cvss_score=5.3,
                    evidence=evidence,
                    cwe="CWE-326",
                    remediation=[
                        "Generate a new private key with at least 2048-bit RSA or 256-bit ECDSA and reissue the certificate."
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
