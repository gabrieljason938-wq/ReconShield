import asyncio
from datetime import datetime, timedelta, timezone
import ipaddress
import os
import ssl
import tempfile
from typing import Any, Callable, Dict, List, Optional, Tuple
import uuid

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID
import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from backend.app.core.config import settings
from backend.app.db.base import Base
from backend.app.engine.net import AuditedNetworkClient
from backend.app.engine.plugins import (
    HstsPlugin,
    HttpToHttpsRedirectPlugin,
    MixedContentPlugin,
    TlsCertificatePlugin,
    TlsProtocolPlugin,
)
from backend.app.models.assessment import Assessment
from backend.app.models.assessment_job import AssessmentJob
from backend.app.models.assessment_scope import AssessmentScope
from backend.app.models.assessment_step import AssessmentStep
from backend.app.models.assessment_target import AssessmentTarget
from backend.app.models.finding import Finding
from backend.app.models.user import User
from backend.app.services.pipeline_runner import PipelineRunner


# ==============================================================================
# 1. Certificate Generator Helpers
# ==============================================================================


def generate_ca() -> Tuple[rsa.RSAPrivateKey, x509.Certificate, str, str]:
    """Generates a self-signed root CA key and certificate."""
    ca_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    subject = issuer = x509.Name([
        x509.NameAttribute(NameOID.ORGANIZATION_NAME, "ReconShield Test CA"),
        x509.NameAttribute(NameOID.COMMON_NAME, "ReconShield Root CA"),
    ])
    now = datetime.now(timezone.utc)
    ca_cert = (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(issuer)
        .public_key(ca_key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(days=10))
        .not_valid_after(now + timedelta(days=365))
        .add_extension(
            x509.BasicConstraints(ca=True, path_length=None),
            critical=True,
        )
        .sign(ca_key, hashes.SHA256())
    )

    cert_pem = ca_cert.public_bytes(serialization.Encoding.PEM)
    key_pem = ca_key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.TraditionalOpenSSL,
        encryption_algorithm=serialization.NoEncryption(),
    )

    with tempfile.NamedTemporaryFile(delete=False, suffix=".crt") as f_crt, \
         tempfile.NamedTemporaryFile(delete=False, suffix=".key") as f_key:
        f_crt.write(cert_pem)
        f_key.write(key_pem)
        crt_path = f_crt.name
        key_path = f_key.name

    return ca_key, ca_cert, crt_path, key_path


def generate_cert_bundle(
    common_name: str = "127.0.0.1",
    san_dns: Optional[List[str]] = None,
    san_ips: Optional[List[str]] = None,
    valid_days: int = 90,
    expired_days_ago: int = 0,
    ca_key: Optional[rsa.RSAPrivateKey] = None,
    ca_cert: Optional[x509.Certificate] = None,
    key_size: int = 2048,
    hash_algo: Any = hashes.SHA256(),
    self_signed: bool = False,
) -> Tuple[str, str]:
    """Generates a leaf certificate and private key, writing them to temp files."""
    key = rsa.generate_private_key(public_exponent=65537, key_size=key_size)
    subject = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, common_name)])
    now = datetime.now(timezone.utc)

    if expired_days_ago > 0:
        not_before = now - timedelta(days=expired_days_ago + 30)
        not_after = now - timedelta(days=expired_days_ago)
    else:
        not_before = now - timedelta(days=1)
        not_after = now + timedelta(days=valid_days)

    builder = (
        x509.CertificateBuilder()
        .subject_name(subject)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(not_before)
        .not_valid_after(not_after)
    )

    # Subject Alternative Names
    alt_names: List[x509.GeneralName] = []
    if san_dns:
        for d in san_dns:
            alt_names.append(x509.DNSName(d))
    if san_ips:
        for ip in san_ips:
            alt_names.append(x509.IPAddress(ipaddress.ip_address(ip)))

    if alt_names:
        builder = builder.add_extension(
            x509.SubjectAlternativeName(alt_names),
            critical=False,
        )

    if self_signed or not ca_key or not ca_cert:
        builder = builder.issuer_name(subject)
        signing_key = key
    else:
        builder = builder.issuer_name(ca_cert.subject)
        signing_key = ca_key

    cert = builder.sign(signing_key, hash_algo)

    cert_pem = cert.public_bytes(serialization.Encoding.PEM)
    key_pem = key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.TraditionalOpenSSL,
        encryption_algorithm=serialization.NoEncryption(),
    )

    with tempfile.NamedTemporaryFile(delete=False, suffix=".crt") as f_crt, \
         tempfile.NamedTemporaryFile(delete=False, suffix=".key") as f_key:
        f_crt.write(cert_pem)
        f_key.write(key_pem)
        crt_path = f_crt.name
        key_path = f_key.name

    return crt_path, key_path


# ==============================================================================
# 2. Local Async Test Server Helpers
# ==============================================================================


async def start_http_server(
    handler_cb: Callable[[str, Dict[str, str]], Tuple[int, Dict[str, str], bytes]],
) -> Tuple[asyncio.Server, int]:
    """Starts a raw HTTP server handling requests with a custom response callback."""
    async def handle_connection(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        try:
            req_line = await reader.readline()
            if not req_line:
                writer.close()
                return
            parts = req_line.decode("utf-8", errors="replace").split()
            path = parts[1] if len(parts) > 1 else "/"

            headers: Dict[str, str] = {}
            while True:
                line = await reader.readline()
                if not line or line in (b"\r\n", b"\n"):
                    break
                h_line = line.decode("utf-8", errors="replace").strip()
                if ":" in h_line:
                    k, v = h_line.split(":", 1)
                    headers[k.strip().lower()] = v.strip()

            status, resp_headers, body = handler_cb(path, headers)
            status_text = {200: "OK", 301: "Moved Permanently", 302: "Found", 308: "Permanent Redirect"}.get(status, "OK")
            header_lines = [f"HTTP/1.1 {status} {status_text}"]
            resp_headers["Content-Length"] = str(len(body))
            for hk, hv in resp_headers.items():
                header_lines.append(f"{hk}: {hv}")
            raw_resp = "\r\n".join(header_lines).encode("utf-8") + b"\r\n\r\n" + body
            writer.write(raw_resp)
            await writer.drain()
        except Exception:
            pass
        finally:
            writer.close()
            try:
                await writer.wait_closed()
            except Exception:
                pass

    server = await asyncio.start_server(handle_connection, "127.0.0.1", 0)
    port = server.sockets[0].getsockname()[1]
    return server, port


async def start_https_server(
    crt_path: str,
    key_path: str,
    handler_cb: Callable[[str, Dict[str, str]], Tuple[int, Dict[str, str], bytes]],
    ssl_context: Optional[ssl.SSLContext] = None,
) -> Tuple[asyncio.Server, int]:
    """Starts an HTTPS server using the specified certificate and key."""
    if ssl_context is None:
        ssl_ctx = ssl.create_default_context(ssl.Purpose.CLIENT_AUTH)
    else:
        ssl_ctx = ssl_context

    try:
        ssl_ctx.set_ciphers("DEFAULT:@SECLEVEL=0")
    except Exception:
        pass
    ssl_ctx.load_cert_chain(certfile=crt_path, keyfile=key_path)

    async def handle_connection(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        try:
            req_line = await reader.readline()
            if not req_line:
                writer.close()
                return
            parts = req_line.decode("utf-8", errors="replace").split()
            path = parts[1] if len(parts) > 1 else "/"

            headers: Dict[str, str] = {}
            while True:
                line = await reader.readline()
                if not line or line in (b"\r\n", b"\n"):
                    break
                h_line = line.decode("utf-8", errors="replace").strip()
                if ":" in h_line:
                    k, v = h_line.split(":", 1)
                    headers[k.strip().lower()] = v.strip()

            status, resp_headers, body = handler_cb(path, headers)
            status_text = {200: "OK", 301: "Moved Permanently", 302: "Found"}.get(status, "OK")
            header_lines = [f"HTTP/1.1 {status} {status_text}"]
            resp_headers["Content-Length"] = str(len(body))
            for hk, hv in resp_headers.items():
                header_lines.append(f"{hk}: {hv}")
            raw_resp = "\r\n".join(header_lines).encode("utf-8") + b"\r\n\r\n" + body
            writer.write(raw_resp)
            await writer.drain()
        except Exception:
            pass
        finally:
            writer.close()
            try:
                await writer.wait_closed()
            except Exception:
                pass

    server = await asyncio.start_server(handle_connection, "127.0.0.1", 0, ssl=ssl_ctx)
    port = server.sockets[0].getsockname()[1]
    return server, port


# ==============================================================================
# 3. Tests: Check 1 - HTTP to HTTPS Redirect
# ==============================================================================


@pytest.mark.asyncio
async def test_http_to_https_redirect_permanent_pass() -> None:
    """Verifies that a 301/308 redirect to https:// produces a PASS observation with no findings."""
    def handler(path: str, headers: Dict[str, str]) -> Tuple[int, Dict[str, str], bytes]:
        return 301, {"Location": "https://127.0.0.1:8443/"}, b""

    server, port = await start_http_server(handler)
    try:
        client = AuditedNetworkClient(
            allowed_lab_scopes=["127.0.0.1", "127.0.0.1:*"],
        )
        plugin = HttpToHttpsRedirectPlugin()
        obs = await plugin.run(f"http://127.0.0.1:{port}/", client)

        assert obs.status == "PASS"
        assert obs.passed is True
        assert len(obs.findings) == 0
        assert obs.evidence["status_code"] == 301
        assert obs.evidence["permanent"] is True
        assert obs.evidence["redirects_to_https"] is True
    finally:
        server.close()
        await server.wait_closed()


@pytest.mark.asyncio
async def test_http_to_https_redirect_temporary_finding() -> None:
    """Verifies that a 302 redirect produces a LOW severity finding."""
    def handler(path: str, headers: Dict[str, str]) -> Tuple[int, Dict[str, str], bytes]:
        return 302, {"Location": "https://127.0.0.1:8443/"}, b""

    server, port = await start_http_server(handler)
    try:
        client = AuditedNetworkClient(
            allowed_lab_scopes=["127.0.0.1", "127.0.0.1:*"],
        )
        plugin = HttpToHttpsRedirectPlugin()
        obs = await plugin.run(f"http://127.0.0.1:{port}/", client)

        assert obs.status == "FINDING"
        assert obs.passed is False
        assert len(obs.findings) == 1
        finding = obs.findings[0]
        assert finding.title == "Non-Permanent HTTP to HTTPS Redirect"
        assert finding.severity == "LOW"
        assert finding.confidence == "CONFIRMED"
    finally:
        server.close()
        await server.wait_closed()


@pytest.mark.asyncio
async def test_http_to_https_redirect_plain_content_finding() -> None:
    """Verifies that serving plain HTTP content directly produces a MEDIUM finding."""
    def handler(path: str, headers: Dict[str, str]) -> Tuple[int, Dict[str, str], bytes]:
        return 200, {"Content-Type": "text/html"}, b"<html>Plain HTTP</html>"

    server, port = await start_http_server(handler)
    try:
        client = AuditedNetworkClient(
            allowed_lab_scopes=["127.0.0.1", "127.0.0.1:*"],
        )
        plugin = HttpToHttpsRedirectPlugin()
        obs = await plugin.run(f"http://127.0.0.1:{port}/", client)

        assert obs.status == "FINDING"
        assert obs.passed is False
        assert len(obs.findings) == 1
        finding = obs.findings[0]
        assert finding.title == "Plain HTTP Content Served Without HTTPS Redirect"
        assert finding.severity == "MEDIUM"
        assert finding.confidence == "CONFIRMED"
    finally:
        server.close()
        await server.wait_closed()


# ==============================================================================
# 4. Tests: Check 2 - Certificate Inspection
# ==============================================================================


@pytest.mark.asyncio
async def test_tls_certificate_valid_cert() -> None:
    """Verifies that a valid CA-signed cert with matching SAN and unexpired validity passes all checks."""
    ca_key, ca_cert, ca_crt_path, ca_key_path = generate_ca()
    crt_path, key_path = generate_cert_bundle(
        common_name="127.0.0.1",
        san_ips=["127.0.0.1"],
        valid_days=60,
        ca_key=ca_key,
        ca_cert=ca_cert,
    )

    def handler(path: str, headers: Dict[str, str]) -> Tuple[int, Dict[str, str], bytes]:
        return 200, {}, b"OK"

    server, port = await start_https_server(crt_path, key_path, handler)
    try:
        # Create client trust context with the test root CA
        client_ctx = ssl.create_default_context()
        client_ctx.load_verify_locations(cafile=ca_crt_path)

        client = AuditedNetworkClient(
            allowed_lab_scopes=["127.0.0.1", "127.0.0.1:*"],
        )
        plugin = TlsCertificatePlugin(custom_ssl_context=client_ctx)
        obs = await plugin.run(f"https://127.0.0.1:{port}/", client)

        assert obs.status == "PASS"
        assert obs.passed is True
        assert len(obs.findings) == 0
        assert obs.evidence["chain_valid"] is True
        assert obs.evidence["is_expired"] is False
        assert obs.evidence["is_self_signed"] is False
        assert obs.evidence["hostname_matches"] is True
        assert obs.evidence["key_size"] == 2048
    finally:
        server.close()
        await server.wait_closed()
        for p in (crt_path, key_path, ca_crt_path, ca_key_path):
            if os.path.exists(p):
                os.unlink(p)


@pytest.mark.asyncio
async def test_tls_certificate_expired_finding() -> None:
    """Verifies that an expired certificate generates a HIGH finding."""
    crt_path, key_path = generate_cert_bundle(
        common_name="127.0.0.1",
        san_ips=["127.0.0.1"],
        expired_days_ago=15,
        self_signed=True,
    )

    def handler(path: str, headers: Dict[str, str]) -> Tuple[int, Dict[str, str], bytes]:
        return 200, {}, b"OK"

    server, port = await start_https_server(crt_path, key_path, handler)
    try:
        client = AuditedNetworkClient(
            allowed_lab_scopes=["127.0.0.1", "127.0.0.1:*"],
        )
        plugin = TlsCertificatePlugin()
        obs = await plugin.run(f"https://127.0.0.1:{port}/", client)

        assert obs.status == "FINDING"
        assert obs.passed is False
        expired_findings = [f for f in obs.findings if f.title == "TLS Certificate Expired"]
        assert len(expired_findings) == 1
        assert expired_findings[0].severity == "HIGH"
        assert obs.evidence["is_expired"] is True
        assert obs.evidence["days_until_expiry"] < 0
    finally:
        server.close()
        await server.wait_closed()
        for p in (crt_path, key_path):
            if os.path.exists(p):
                os.unlink(p)


@pytest.mark.asyncio
async def test_tls_certificate_expiring_soon_14_days() -> None:
    """Verifies that a certificate expiring within 14 days triggers a MEDIUM finding."""
    crt_path, key_path = generate_cert_bundle(
        common_name="127.0.0.1",
        san_ips=["127.0.0.1"],
        valid_days=7,  # Expiring in 7 days
        self_signed=True,
    )

    def handler(path: str, headers: Dict[str, str]) -> Tuple[int, Dict[str, str], bytes]:
        return 200, {}, b"OK"

    server, port = await start_https_server(crt_path, key_path, handler)
    try:
        client = AuditedNetworkClient(
            allowed_lab_scopes=["127.0.0.1", "127.0.0.1:*"],
        )
        plugin = TlsCertificatePlugin()
        obs = await plugin.run(f"https://127.0.0.1:{port}/", client)

        assert obs.status == "FINDING"
        exp_findings = [f for f in obs.findings if "Within 14 Days" in f.title]
        assert len(exp_findings) == 1
        assert exp_findings[0].severity == "MEDIUM"
    finally:
        server.close()
        await server.wait_closed()
        for p in (crt_path, key_path):
            if os.path.exists(p):
                os.unlink(p)


@pytest.mark.asyncio
async def test_tls_certificate_self_signed_finding() -> None:
    """Verifies that a self-signed certificate generates a Self-Signed HIGH finding."""
    crt_path, key_path = generate_cert_bundle(
        common_name="127.0.0.1",
        san_ips=["127.0.0.1"],
        valid_days=60,
        self_signed=True,
    )

    def handler(path: str, headers: Dict[str, str]) -> Tuple[int, Dict[str, str], bytes]:
        return 200, {}, b"OK"

    server, port = await start_https_server(crt_path, key_path, handler)
    try:
        client = AuditedNetworkClient(
            allowed_lab_scopes=["127.0.0.1", "127.0.0.1:*"],
        )
        plugin = TlsCertificatePlugin()
        obs = await plugin.run(f"https://127.0.0.1:{port}/", client)

        assert obs.status == "FINDING"
        self_signed_findings = [f for f in obs.findings if f.title == "Self-Signed TLS Certificate"]
        assert len(self_signed_findings) == 1
        assert self_signed_findings[0].severity == "HIGH"
        assert obs.evidence["is_self_signed"] is True
    finally:
        server.close()
        await server.wait_closed()
        for p in (crt_path, key_path):
            if os.path.exists(p):
                os.unlink(p)


@pytest.mark.asyncio
async def test_tls_certificate_hostname_mismatch_finding() -> None:
    """Verifies that a certificate issued for a different hostname triggers a Hostname Mismatch finding."""
    crt_path, key_path = generate_cert_bundle(
        common_name="mismatch.example.com",
        san_dns=["mismatch.example.com"],  # Does NOT match 127.0.0.1
        valid_days=60,
        self_signed=True,
    )

    def handler(path: str, headers: Dict[str, str]) -> Tuple[int, Dict[str, str], bytes]:
        return 200, {}, b"OK"

    server, port = await start_https_server(crt_path, key_path, handler)
    try:
        client = AuditedNetworkClient(
            allowed_lab_scopes=["127.0.0.1", "127.0.0.1:*"],
        )
        plugin = TlsCertificatePlugin()
        obs = await plugin.run(f"https://127.0.0.1:{port}/", client)

        assert obs.status == "FINDING"
        mismatch_findings = [f for f in obs.findings if f.title == "TLS Certificate Hostname Mismatch"]
        assert len(mismatch_findings) == 1
        assert mismatch_findings[0].severity == "HIGH"
        assert obs.evidence["hostname_matches"] is False
    finally:
        server.close()
        await server.wait_closed()
        for p in (crt_path, key_path):
            if os.path.exists(p):
                os.unlink(p)


@pytest.mark.asyncio
async def test_tls_certificate_weak_key_size_finding() -> None:
    """Verifies that a 1024-bit RSA key generates a Weak Public Key Size finding."""
    crt_path, key_path = generate_cert_bundle(
        common_name="127.0.0.1",
        san_ips=["127.0.0.1"],
        valid_days=60,
        key_size=1024,
        self_signed=True,
    )

    def handler(path: str, headers: Dict[str, str]) -> Tuple[int, Dict[str, str], bytes]:
        return 200, {}, b"OK"

    server, port = await start_https_server(crt_path, key_path, handler)
    try:
        client = AuditedNetworkClient(
            allowed_lab_scopes=["127.0.0.1", "127.0.0.1:*"],
        )
        plugin = TlsCertificatePlugin()
        obs = await plugin.run(f"https://127.0.0.1:{port}/", client)

        assert obs.status == "FINDING"
        key_findings = [f for f in obs.findings if f.title == "Weak TLS Public Key Size"]
        assert len(key_findings) == 1
        assert key_findings[0].severity == "MEDIUM"
        assert obs.evidence["key_size"] == 1024
        assert obs.evidence["is_weak_key_size"] is True
    finally:
        server.close()
        await server.wait_closed()
        for p in (crt_path, key_path):
            if os.path.exists(p):
                os.unlink(p)


@pytest.mark.asyncio
async def test_tls_certificate_weak_signature_algorithm_finding() -> None:
    """Verifies that a certificate with a weak signature algorithm generates a Weak Signature Algorithm finding."""
    from unittest.mock import AsyncMock
    from backend.app.engine.net import CertificateInfo

    mock_client = AsyncMock()
    mock_client.get_certificate_info.return_value = CertificateInfo(
        subject="CN=127.0.0.1",
        issuer="CN=127.0.0.1",
        serial_number="1234",
        not_before=datetime.now(timezone.utc) - timedelta(days=1),
        not_after=datetime.now(timezone.utc) + timedelta(days=60),
        days_until_expiry=60.0,
        is_expired=False,
        is_expiring_soon_14=False,
        is_expiring_soon_30=False,
        is_self_signed=False,
        hostname_matches=True,
        san_list=["127.0.0.1"],
        signature_algorithm="sha1WithRSAEncryption",
        is_weak_signature=True,
        public_key_type="RSA",
        key_size=2048,
        is_weak_key_size=False,
        chain_valid=True,
    )
    plugin = TlsCertificatePlugin()
    obs = await plugin.run("https://127.0.0.1:443/", mock_client)

    assert obs.status == "FINDING"
    sig_findings = [f for f in obs.findings if f.title == "Weak TLS Certificate Signature Algorithm"]
    assert len(sig_findings) == 1
    assert sig_findings[0].severity == "HIGH"
    assert obs.evidence["is_weak_signature"] is True


# ==============================================================================
# 5. Tests: Check 3 - Protocol Support
# ==============================================================================


@pytest.mark.asyncio
async def test_tls_protocol_support_deprecated_tls10_finding() -> None:
    """Verifies that accepting a TLS 1.0 handshake triggers a Deprecated TLS 1.0 finding."""
    crt_path, key_path = generate_cert_bundle(common_name="127.0.0.1", san_ips=["127.0.0.1"])

    ssl_ctx = ssl.create_default_context(ssl.Purpose.CLIENT_AUTH)
    try:
        ssl_ctx.minimum_version = ssl.TLSVersion.TLSv1
    except Exception:
        pass

    def handler(path: str, headers: Dict[str, str]) -> Tuple[int, Dict[str, str], bytes]:
        return 200, {}, b"OK"

    server, port = await start_https_server(crt_path, key_path, handler, ssl_context=ssl_ctx)
    try:
        client = AuditedNetworkClient(
            allowed_lab_scopes=["127.0.0.1", "127.0.0.1:*"],
        )
        plugin = TlsProtocolPlugin()
        obs = await plugin.run(f"https://127.0.0.1:{port}/", client)

        # If OS/OpenSSL supports TLS 1.0 negotiation, finding is generated
        if obs.evidence["tls_1_0_supported"]:
            assert obs.status == "FINDING"
            tls10_findings = [f for f in obs.findings if "TLS 1.0" in f.title]
            assert len(tls10_findings) == 1
            assert tls10_findings[0].severity == "MEDIUM"
        else:
            # OpenSSL policy on host disabled TLS 1.0 at system level
            assert obs.status == "PASS"
    finally:
        server.close()
        await server.wait_closed()
        for p in (crt_path, key_path):
            if os.path.exists(p):
                os.unlink(p)


@pytest.mark.asyncio
async def test_tls_protocol_support_modern_tls_pass() -> None:
    """Verifies that a server requiring TLS 1.2+ produces PASS with no deprecated protocol findings."""
    crt_path, key_path = generate_cert_bundle(common_name="127.0.0.1", san_ips=["127.0.0.1"])

    ssl_ctx = ssl.create_default_context(ssl.Purpose.CLIENT_AUTH)
    ssl_ctx.minimum_version = ssl.TLSVersion.TLSv1_2

    def handler(path: str, headers: Dict[str, str]) -> Tuple[int, Dict[str, str], bytes]:
        return 200, {}, b"OK"

    server, port = await start_https_server(crt_path, key_path, handler, ssl_context=ssl_ctx)
    try:
        client = AuditedNetworkClient(
            allowed_lab_scopes=["127.0.0.1", "127.0.0.1:*"],
        )
        plugin = TlsProtocolPlugin()
        obs = await plugin.run(f"https://127.0.0.1:{port}/", client)

        assert obs.status == "PASS"
        assert obs.passed is True
        assert len(obs.findings) == 0
        assert obs.evidence["tls_1_0_supported"] is False
        assert obs.evidence["tls_1_1_supported"] is False
    finally:
        server.close()
        await server.wait_closed()
        for p in (crt_path, key_path):
            if os.path.exists(p):
                os.unlink(p)


# ==============================================================================
# 6. Tests: Check 4 - HSTS Inspection
# ==============================================================================


@pytest.mark.asyncio
async def test_hsts_valid_pass() -> None:
    """Verifies that a full valid HSTS header passes with correct directive parsing."""
    crt_path, key_path = generate_cert_bundle(common_name="127.0.0.1", san_ips=["127.0.0.1"])

    def handler(path: str, headers: Dict[str, str]) -> Tuple[int, Dict[str, str], bytes]:
        return 200, {"Strict-Transport-Security": "max-age=31536000; includeSubDomains; preload"}, b"OK"

    server, port = await start_https_server(crt_path, key_path, handler)
    try:
        client = AuditedNetworkClient(
            allowed_lab_scopes=["127.0.0.1", "127.0.0.1:*"],
            verify_ssl=False,
        )
        plugin = HstsPlugin()
        obs = await plugin.run(f"https://127.0.0.1:{port}/", client)

        assert obs.status == "PASS"
        assert obs.passed is True
        assert len(obs.findings) == 0
        assert obs.evidence["header_present"] is True
        assert obs.evidence["max_age"] == 31536000
        assert obs.evidence["includeSubDomains"] is True
        assert obs.evidence["preload"] is True
    finally:
        server.close()
        await server.wait_closed()
        for p in (crt_path, key_path):
            if os.path.exists(p):
                os.unlink(p)


@pytest.mark.asyncio
async def test_hsts_missing_finding() -> None:
    """Verifies that a missing HSTS header generates a MEDIUM finding."""
    crt_path, key_path = generate_cert_bundle(common_name="127.0.0.1", san_ips=["127.0.0.1"])

    def handler(path: str, headers: Dict[str, str]) -> Tuple[int, Dict[str, str], bytes]:
        return 200, {}, b"OK"

    server, port = await start_https_server(crt_path, key_path, handler)
    try:
        client = AuditedNetworkClient(
            allowed_lab_scopes=["127.0.0.1", "127.0.0.1:*"],
            verify_ssl=False,
        )
        plugin = HstsPlugin()
        obs = await plugin.run(f"https://127.0.0.1:{port}/", client)

        assert obs.status == "FINDING"
        assert obs.passed is False
        assert len(obs.findings) == 1
        finding = obs.findings[0]
        assert finding.title == "Missing Strict-Transport-Security (HSTS) Header"
        assert finding.severity == "MEDIUM"
        assert obs.evidence["header_present"] is False
    finally:
        server.close()
        await server.wait_closed()
        for p in (crt_path, key_path):
            if os.path.exists(p):
                os.unlink(p)


@pytest.mark.asyncio
async def test_hsts_short_max_age_finding() -> None:
    """Verifies that an HSTS header with max-age < 180 days generates a LOW finding."""
    crt_path, key_path = generate_cert_bundle(common_name="127.0.0.1", san_ips=["127.0.0.1"])

    def handler(path: str, headers: Dict[str, str]) -> Tuple[int, Dict[str, str], bytes]:
        return 200, {"Strict-Transport-Security": "max-age=86400"}, b"OK"

    server, port = await start_https_server(crt_path, key_path, handler)
    try:
        client = AuditedNetworkClient(
            allowed_lab_scopes=["127.0.0.1", "127.0.0.1:*"],
            verify_ssl=False,
        )
        plugin = HstsPlugin()
        obs = await plugin.run(f"https://127.0.0.1:{port}/", client)

        assert obs.status == "FINDING"
        short_findings = [f for f in obs.findings if f.title == "HSTS Header Has Short max-age Duration"]
        assert len(short_findings) == 1
        assert short_findings[0].severity == "LOW"
    finally:
        server.close()
        await server.wait_closed()
        for p in (crt_path, key_path):
            if os.path.exists(p):
                os.unlink(p)


# ==============================================================================
# 7. Tests: Check 5 - Mixed Content Indicator
# ==============================================================================


@pytest.mark.asyncio
async def test_mixed_content_clean_html_pass() -> None:
    """Verifies that clean HTML without http:// subresources passes."""
    crt_path, key_path = generate_cert_bundle(common_name="127.0.0.1", san_ips=["127.0.0.1"])

    def handler(path: str, headers: Dict[str, str]) -> Tuple[int, Dict[str, str], bytes]:
        html = b"<!DOCTYPE html><html><head><script src='https://cdn.example.com/app.js'></script></head><body><h1>Hello</h1></body></html>"
        return 200, {"Content-Type": "text/html; charset=utf-8"}, html

    server, port = await start_https_server(crt_path, key_path, handler)
    try:
        client = AuditedNetworkClient(
            allowed_lab_scopes=["127.0.0.1", "127.0.0.1:*"],
            verify_ssl=False,
        )
        plugin = MixedContentPlugin()
        obs = await plugin.run(f"https://127.0.0.1:{port}/", client)

        assert obs.status == "PASS"
        assert obs.passed is True
        assert len(obs.findings) == 0
        assert obs.evidence["total_mixed_resources"] == 0
    finally:
        server.close()
        await server.wait_closed()
        for p in (crt_path, key_path):
            if os.path.exists(p):
                os.unlink(p)


@pytest.mark.asyncio
async def test_mixed_content_active_finding() -> None:
    """Verifies that active mixed content (<script src='http://...'>) generates a HIGH finding."""
    crt_path, key_path = generate_cert_bundle(common_name="127.0.0.1", san_ips=["127.0.0.1"])

    def handler(path: str, headers: Dict[str, str]) -> Tuple[int, Dict[str, str], bytes]:
        html = (
            b"<!DOCTYPE html><html><head>"
            b"<script src='http://insecure.example.com/analytics.js'></script>"
            b"</head><body><h1>Secure Page</h1></body></html>"
        )
        return 200, {"Content-Type": "text/html"}, html

    server, port = await start_https_server(crt_path, key_path, handler)
    try:
        client = AuditedNetworkClient(
            allowed_lab_scopes=["127.0.0.1", "127.0.0.1:*"],
            verify_ssl=False,
        )
        plugin = MixedContentPlugin()
        obs = await plugin.run(f"https://127.0.0.1:{port}/", client)

        assert obs.status == "FINDING"
        assert obs.passed is False
        active_findings = [f for f in obs.findings if f.title == "Active Mixed Content in HTML Response"]
        assert len(active_findings) == 1
        assert active_findings[0].severity == "HIGH"
        assert obs.evidence["active_count"] == 1
    finally:
        server.close()
        await server.wait_closed()
        for p in (crt_path, key_path):
            if os.path.exists(p):
                os.unlink(p)


@pytest.mark.asyncio
async def test_mixed_content_passive_finding() -> None:
    """Verifies that passive mixed content (<img src='http://...'>) generates a MEDIUM finding."""
    crt_path, key_path = generate_cert_bundle(common_name="127.0.0.1", san_ips=["127.0.0.1"])

    def handler(path: str, headers: Dict[str, str]) -> Tuple[int, Dict[str, str], bytes]:
        html = (
            b"<!DOCTYPE html><html><body>"
            b"<img src='http://insecure.example.com/logo.png'>"
            b"</body></html>"
        )
        return 200, {"Content-Type": "text/html"}, html

    server, port = await start_https_server(crt_path, key_path, handler)
    try:
        client = AuditedNetworkClient(
            allowed_lab_scopes=["127.0.0.1", "127.0.0.1:*"],
            verify_ssl=False,
        )
        plugin = MixedContentPlugin()
        obs = await plugin.run(f"https://127.0.0.1:{port}/", client)

        assert obs.status == "FINDING"
        assert obs.passed is False
        passive_findings = [f for f in obs.findings if f.title == "Passive Mixed Content in HTML Response"]
        assert len(passive_findings) == 1
        assert passive_findings[0].severity == "MEDIUM"
        assert obs.evidence["passive_count"] == 1
    finally:
        server.close()
        await server.wait_closed()
        for p in (crt_path, key_path):
            if os.path.exists(p):
                os.unlink(p)


@pytest.mark.asyncio
async def test_mixed_content_non_html_skipped() -> None:
    """Verifies that JSON responses skip mixed content parsing."""
    crt_path, key_path = generate_cert_bundle(common_name="127.0.0.1", san_ips=["127.0.0.1"])

    def handler(path: str, headers: Dict[str, str]) -> Tuple[int, Dict[str, str], bytes]:
        return 200, {"Content-Type": "application/json"}, b'{"status": "ok"}'

    server, port = await start_https_server(crt_path, key_path, handler)
    try:
        client = AuditedNetworkClient(
            allowed_lab_scopes=["127.0.0.1", "127.0.0.1:*"],
            verify_ssl=False,
        )
        plugin = MixedContentPlugin()
        obs = await plugin.run(f"https://127.0.0.1:{port}/", client)

        assert obs.status == "SKIP"
        assert obs.passed is True
        assert len(obs.findings) == 0
    finally:
        server.close()
        await server.wait_closed()
        for p in (crt_path, key_path):
            if os.path.exists(p):
                os.unlink(p)


# ==============================================================================
# 8. Tests: Fault Containment (Plugins Never Crash Job)
# ==============================================================================


@pytest.mark.asyncio
async def test_check_failure_recorded_without_crashing_job() -> None:
    """Verifies that when a target port is closed or connection refused, check records ERROR without raising."""
    client = AuditedNetworkClient(
        allowed_lab_scopes=["127.0.0.1", "127.0.0.1:*"],
    )
    # Port 59999 is closed
    plugin = HttpToHttpsRedirectPlugin()
    obs = await plugin.run("http://127.0.0.1:59999/", client)

    assert obs.status == "ERROR"
    assert obs.passed is False
    assert obs.error_message is not None
    assert "error" in obs.evidence


# ==============================================================================
# 9. Full PipelineRunner Stage 3 & 4 Integration Test
# ==============================================================================


@pytest.mark.asyncio
async def test_pipeline_stage3_and_stage4_full_integration(monkeypatch: pytest.MonkeyPatch) -> None:
    """
    Executes a full assessment pipeline through Stage 3 and Stage 4.
    Probes an HTTPS test server serving missing HSTS and active mixed content.
    Verifies that findings are created in the database and correlated in Stage 4.
    """
    crt_path, key_path = generate_cert_bundle(
        common_name="127.0.0.1",
        san_ips=["127.0.0.1"],
        valid_days=60,
        self_signed=True,
    )

    def handler(path: str, headers: Dict[str, str]) -> Tuple[int, Dict[str, str], bytes]:
        # Missing HSTS and active mixed content
        html = b"<!DOCTYPE html><html><head><script src='http://cdn.example.com/bad.js'></script></head><body>Test</body></html>"
        return 200, {"Content-Type": "text/html"}, html

    server, port = await start_https_server(crt_path, key_path, handler)
    monkeypatch.setattr(settings, "ALLOWED_TARGET_PORTS", list(settings.ALLOWED_TARGET_PORTS) + [port])
    monkeypatch.setattr(settings, "ALLOWED_LAB_SCOPES", list(settings.ALLOWED_LAB_SCOPES) + ["127.0.0.1", "127.0.0.1:*"])

    # In-memory database for full pipeline run
    engine = create_async_engine("sqlite+aiosqlite:///:memory:", echo=False)
    async_session = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    try:
        now = datetime.now(timezone.utc)
        user_id = uuid.uuid4()
        asmt_id = uuid.uuid4()
        job_id = uuid.uuid4()

        async with async_session() as session:
            user = User(
                id=user_id,
                email="admin@reconshield.local",
                password_hash="argon2id$mockhash",
                role="ADMIN",
                name="Security Assessor",
            )
            session.add(user)

            asmt = Assessment(
                id=asmt_id,
                name="Stage 3 Security Checks Test",
                status="QUEUED",
                created_by=user_id,
                authorization_confirmed=True,
            )
            session.add(asmt)

            job = AssessmentJob(
                id=job_id,
                assessment_id=asmt_id,
                status="QUEUED",
            )
            session.add(job)

            scope = AssessmentScope(
                id=uuid.uuid4(),
                pattern="127.0.0.1",
                owner="Security Team",
                created_by=user_id,
                verification_status="VERIFIED",
            )
            session.add(scope)

            # Mark target as VERIFIED so Stage 3 inspects it
            target = AssessmentTarget(
                id=uuid.uuid4(),
                assessment_id=asmt_id,
                url=f"https://127.0.0.1:{port}",
                hostname="127.0.0.1",
                port=port,
                authorization_confirmed=True,
                verification_token="rs-verify-stage3test",
                verification_expires_at=now + timedelta(days=30),
                verification_status="VERIFIED",
                verification_method="LAB_SCOPE",
                verified_at=now,
            )
            session.add(target)
            await session.commit()

        # Create audited network client configured for test loopback
        network_client = AuditedNetworkClient(
            job_id=str(job_id),
            assessment_id=str(asmt_id),
            allowed_lab_scopes=["127.0.0.1", "127.0.0.1:*"],
            verify_ssl=False,
            session_factory=async_session,
        )

        runner = PipelineRunner(
            session_factory=async_session,
            network_client=network_client,
            txt_resolver=lambda name: ["rs-verify-stage3test"],
            dns_query_func=lambda domain, rtype: ["127.0.0.1"] if rtype == "A" else [],
            dnssec_func=lambda domain: False,
            ct_discovery_func=lambda domain: [],
        )

        result = await runner.run(job_id)
        assert result == "COMPLETED"

        # Verify steps and findings in DB
        async with async_session() as session:
            # Steps verification
            step_res = await session.execute(
                select(AssessmentStep)
                .where(AssessmentStep.assessment_id == asmt_id)
                .order_by(AssessmentStep.order_index.asc())
            )
            steps = list(step_res.scalars().all())
            assert len(steps) == 5
            for s in steps:
                assert s.state == "completed"

            # Stage 3 step message check
            stage3_step = steps[2]
            assert "Security check plugins executed" in (stage3_step.message or "")

            # Stage 4 step message check
            stage4_step = steps[3]
            assert "Vulnerability correlation complete" in (stage4_step.message or "")

            # Findings check
            findings_res = await session.execute(
                select(Finding).where(Finding.assessment_id == asmt_id)
            )
            findings = list(findings_res.scalars().all())
            assert len(findings) > 0

            titles = [f.title for f in findings]
            # Must have identified Missing HSTS or Active Mixed Content or Self-signed cert
            assert any("HSTS" in t for t in titles)
            assert any("Mixed Content" in t for t in titles)

    finally:
        server.close()
        await server.wait_closed()
        await engine.dispose()
        for p in (crt_path, key_path):
            if os.path.exists(p):
                os.unlink(p)
