"""
ReconShield Test Lab: Certificate Generation Helper
Provides programmatic generation of test X.509 certificates:
- Expired self-signed certificate (misconfigured lab)
- Valid trusted/control certificate (hardened lab)
"""

import ipaddress
from datetime import datetime, timedelta, timezone
from typing import Tuple
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID


def generate_test_cert_and_key(
    hostname: str = "misconfigured.reconshield.local",
    expired: bool = False,
    self_signed: bool = True,
    days_valid: int = 365,
) -> Tuple[bytes, bytes]:
    """Generates an RSA private key and X.509 certificate in PEM format."""
    key = rsa.generate_private_key(
        public_exponent=65537,
        key_size=2048,
    )

    now = datetime.now(timezone.utc)
    if expired:
        not_before = now - timedelta(days=60)
        not_after = now - timedelta(days=15)
    else:
        not_before = now - timedelta(days=1)
        not_after = now + timedelta(days=days_valid)

    subject = issuer = x509.Name([
        x509.NameAttribute(NameOID.COUNTRY_NAME, "US"),
        x509.NameAttribute(NameOID.ORGANIZATION_NAME, "ReconShield Test Lab"),
        x509.NameAttribute(NameOID.COMMON_NAME, hostname),
    ])

    cert_builder = (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(issuer)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(not_before)
        .not_valid_after(not_after)
        .add_extension(
            x509.SubjectAlternativeName([x509.DNSName(hostname), x509.DNSName("localhost"), x509.IPAddress(ipaddress.IPv4Address("127.0.0.1"))]),
            critical=False,
        )
    )

    cert = cert_builder.sign(key, hashes.SHA256())

    cert_pem = cert.public_bytes(serialization.Encoding.PEM)
    key_pem = key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.TraditionalOpenSSL,
        encryption_algorithm=serialization.NoEncryption(),
    )

    return cert_pem, key_pem
