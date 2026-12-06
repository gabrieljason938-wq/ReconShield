import ast
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import threading
import time
from typing import List
import pytest
from sqlalchemy import select

from backend.app.core.config import settings
from backend.app.engine.net import (
    AuditedNetworkClient,
    EngineKillSwitchActiveError,
    OversizedResponseError,
    RedirectLoopError,
    SSRFBlockedError,
    open_audited_tcp_stream,
    redact_secrets_from_headers,
    redact_secrets_from_url,
)
from backend.app.models.request_log import RequestLog
from backend.tests.conftest import TestSessionLocal


# ==============================================================================
# 1. Local HTTP Test Server
# ==============================================================================

class MockServerHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        # Suppress standard logging during tests
        pass

    def do_GET(self):
        if self.path == "/ok":
            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.send_header("Content-Length", "2")
            self.end_headers()
            self.wfile.write(b"OK")

        elif self.path == "/slow":
            # Sleep longer than the client's test read_timeout
            time.sleep(0.5)
            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.send_header("Content-Length", "4")
            self.end_headers()
            self.wfile.write(b"SLOW")

        elif self.path == "/oversized":
            # Serve 64KB of data (used with client max_response_bytes = 1024)
            data = b"X" * 65536
            self.send_response(200)
            self.send_header("Content-Type", "application/octet-stream")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        elif self.path == "/redirect-loop":
            self.send_response(302)
            self.send_header("Location", "/redirect-loop")
            self.send_header("Content-Length", "0")
            self.end_headers()

        elif self.path == "/redirect-to-external":
            self.send_response(302)
            self.send_header("Location", "https://unauthorized-thirdparty.com/secret")
            self.send_header("Content-Length", "0")
            self.end_headers()

        elif self.path == "/redirect-chain-1":
            self.send_response(302)
            self.send_header("Location", "/redirect-chain-2")
            self.send_header("Content-Length", "0")
            self.end_headers()

        elif self.path == "/redirect-chain-2":
            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.send_header("Content-Length", "5")
            self.end_headers()
            self.wfile.write(b"CHAIN")

        elif self.path.startswith("/secret-leak"):
            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.send_header("Content-Length", "8")
            self.end_headers()
            self.wfile.write(b"RECEIVED")

        else:
            self.send_response(404)
            self.end_headers()


@pytest.fixture(scope="module")
def local_test_server():
    """Spawns an in-process multithreaded test HTTP server on a random port."""
    server = ThreadingHTTPServer(("127.0.0.1", 0), MockServerHandler)
    host, port = server.server_address
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base_url = f"http://{host}:{port}"
    yield {"host": host, "port": port, "base_url": base_url}
    server.shutdown()
    server.server_close()


# ==============================================================================
# 2. Strict Gateway Architecture Lint Test
# ==============================================================================

def test_forbidden_network_imports_in_engine():
    """
    Architectural boundary rule:
    app/engine/net.py (backend/app/engine/net.py) is the ONLY module permitted
    to import network libraries (httpx, requests, socket, ssl, urllib.request, aiohttp).
    Any other module in app/engine importing these will fail this test.
    """
    forbidden_modules = {"httpx", "requests", "socket", "ssl", "urllib.request", "aiohttp", "websocket"}

    engine_dirs = [
        Path("backend/app/engine"),
        Path("app/engine"),
    ]

    for engine_dir in engine_dirs:
        if not engine_dir.exists():
            continue

        for py_file in engine_dir.glob("*.py"):
            if py_file.name == "net.py":
                # net.py is the designated network gateway
                continue

            with open(py_file, "r", encoding="utf-8") as f:
                tree = ast.parse(f.read(), filename=str(py_file))

            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        base_mod = alias.name.split(".")[0]
                        assert alias.name not in forbidden_modules and base_mod not in forbidden_modules, (
                            f"Forbidden network library '{alias.name}' imported in '{py_file}'. "
                            f"Only app/engine/net.py may make outbound network calls."
                        )
                elif isinstance(node, ast.ImportFrom):
                    if node.module:
                        base_mod = node.module.split(".")[0]
                        assert node.module not in forbidden_modules and base_mod not in forbidden_modules, (
                            f"Forbidden network library '{node.module}' imported in '{py_file}'. "
                            f"Only app/engine/net.py may make outbound network calls."
                        )


# ==============================================================================
# 3. Secret Redaction Tests
# ==============================================================================

def test_secret_redaction_in_urls():
    url = "https://user:SuperSecretPassword123@api.example.com/v1/auth?token=my_secret_token&id=42&apiKey=xyz987"
    redacted = redact_secrets_from_url(url)

    assert "SuperSecretPassword123" not in redacted
    assert "my_secret_token" not in redacted
    assert "xyz987" not in redacted
    assert "[REDACTED]" in redacted
    assert "id=42" in redacted


def test_secret_redaction_in_headers():
    headers = {
        "Authorization": "Bearer secret_jwt_token_here",
        "Cookie": "session_id=abcdef123456",
        "X-API-Key": "secret-api-key-999",
        "Content-Type": "application/json",
        "Accept": "*/*",
    }
    redacted = redact_secrets_from_headers(headers)

    assert redacted["Authorization"] == "[REDACTED]"
    assert redacted["Cookie"] == "[REDACTED]"
    assert redacted["X-API-Key"] == "[REDACTED]"
    assert redacted["Content-Type"] == "application/json"
    assert redacted["Accept"] == "*/*"


# ==============================================================================
# 4. Perimeter Defense Tests
# ==============================================================================

@pytest.mark.asyncio
async def test_blocked_private_ip():
    """
    SSRF Defense: Any attempt to connect to RFC 1918 private IPs or AWS metadata
    without explicit lab scope authorization must be blocked immediately.
    """
    client = AuditedNetworkClient(allowed_lab_scopes=[])

    # 10.0.0.1 (RFC 1918)
    with pytest.raises(SSRFBlockedError) as exc_info:
        await client.get("http://10.0.0.1/admin")
    assert "SSRF violation" in str(exc_info.value) or "restricted" in str(exc_info.value)

    # 169.254.169.254 (Cloud metadata)
    with pytest.raises(SSRFBlockedError) as exc_info:
        await client.get("http://169.254.169.254/latest/meta-data")
    assert "metadata" in str(exc_info.value).lower() or "restricted" in str(exc_info.value).lower()

    # 127.0.0.1 (Loopback)
    with pytest.raises(SSRFBlockedError) as exc_info:
        await client.get("http://127.0.0.1:8080/")
    assert "loopback" in str(exc_info.value).lower() or "restricted" in str(exc_info.value).lower()


@pytest.mark.asyncio
async def test_dns_rebinding_simulation():
    """
    DNS Rebinding (TOCTOU) defense:
    Hostname initially resolves to a public IP, but re-resolution at connection
    time returns a private IP. The client must detect the private IP and block it.
    """
    lookup_count = 0

    def rebinding_resolver(host: str, port: int) -> List[str]:
        nonlocal lookup_count
        lookup_count += 1
        if lookup_count == 1:
            # First lookup: returns valid public IP (e.g. Example.com)
            return ["93.184.216.34"]
        else:
            # Subsequent lookup (rebinding attack): returns loopback/private IP
            return ["127.0.0.1"]

    # Initial pre-flight verification observes public IP
    initial_ips = rebinding_resolver("rebinding-target.attacker.com", 80)
    assert initial_ips == ["93.184.216.34"]

    client = AuditedNetworkClient(
        allowed_lab_scopes=[],
        dns_resolver=rebinding_resolver,
    )

    # The client re-resolves and validates the IP directly at connection time
    with pytest.raises(SSRFBlockedError) as exc_info:
        await client.get("http://rebinding-target.attacker.com/")

    assert "restricted" in str(exc_info.value).lower() or "loopback" in str(exc_info.value).lower()


@pytest.mark.asyncio
async def test_redirect_to_out_of_scope_host(local_test_server):
    """
    Manual redirect handling:
    When a target redirects to an out-of-scope host, the client must:
    1. Re-validate the scope of the destination.
    2. NOT follow the redirect.
    3. Record a CrossScopeRedirectObservation for evidence.
    4. Return the 302 response to the caller without visiting the destination.
    """
    host = local_test_server["host"]
    port = local_test_server["port"]

    def scope_checker(hostname: str) -> bool:
        # Only allow the local test server's host
        return hostname in (host, "localhost", "127.0.0.1")

    client = AuditedNetworkClient(
        allowed_lab_scopes=[host, "127.0.0.1"],
        scope_checker=scope_checker,
    )

    resp = await client.get(f"http://{host}:{port}/redirect-to-external")
    assert resp.status_code == 302
    assert resp.cross_scope_redirect is not None
    assert resp.cross_scope_redirect.hostname == "unauthorized-thirdparty.com"
    assert resp.cross_scope_redirect.is_in_scope is False
    assert resp.cross_scope_redirect.requires_authorization is True


@pytest.mark.asyncio
async def test_oversized_response(local_test_server):
    """
    Resource limits: If a response body exceeds max_response_bytes,
    streaming must abort immediately and raise OversizedResponseError.
    """
    host = local_test_server["host"]
    port = local_test_server["port"]

    # Configure client with 1KB limit; server serves 64KB
    client = AuditedNetworkClient(
        allowed_lab_scopes=[host, "127.0.0.1"],
        max_response_bytes=1024,  # 1 KB
    )

    with pytest.raises(OversizedResponseError) as exc_info:
        await client.get(f"http://{host}:{port}/oversized")

    assert "exceeded maximum permitted cap" in str(exc_info.value).lower()


@pytest.mark.asyncio
async def test_slow_response_timeout(local_test_server):
    """
    Timeouts: A response taking longer than read_timeout must trigger TimeoutError.
    """
    host = local_test_server["host"]
    port = local_test_server["port"]

    # Configure client with 100ms read timeout; server delays 500ms
    client = AuditedNetworkClient(
        allowed_lab_scopes=[host, "127.0.0.1"],
        read_timeout=0.1,  # 100ms
    )

    with pytest.raises(TimeoutError) as exc_info:
        await client.get(f"http://{host}:{port}/slow")

    assert "timeout" in str(exc_info.value).lower()


@pytest.mark.asyncio
async def test_redirect_loop_detected(local_test_server):
    """
    Cyclical redirect loop: Server redirects /redirect-loop -> /redirect-loop.
    Client must detect the cycle and raise RedirectLoopError.
    """
    host = local_test_server["host"]
    port = local_test_server["port"]

    client = AuditedNetworkClient(
        allowed_lab_scopes=[host, "127.0.0.1"],
        max_redirects=5,
    )

    with pytest.raises(RedirectLoopError) as exc_info:
        await client.get(f"http://{host}:{port}/redirect-loop")

    assert "loop detected" in str(exc_info.value).lower()


@pytest.mark.asyncio
async def test_engine_kill_switch_active(local_test_server):
    """
    Emergency kill-switch: When ENGINE_KILL_SWITCH is enabled,
    outbound requests must be rejected immediately before opening sockets.
    """
    host = local_test_server["host"]
    port = local_test_server["port"]

    client = AuditedNetworkClient(
        allowed_lab_scopes=[host, "127.0.0.1"],
    )

    # Enable kill switch
    original_switch = settings.ENGINE_KILL_SWITCH
    try:
        settings.ENGINE_KILL_SWITCH = True
        with pytest.raises(EngineKillSwitchActiveError) as exc_info:
            await client.get(f"http://{host}:{port}/ok")
        assert "kill-switch is active" in str(exc_info.value).lower()
    finally:
        settings.ENGINE_KILL_SWITCH = original_switch


@pytest.mark.asyncio
async def test_request_logging_with_secrets_redacted(local_test_server):
    """
    Auditability: Every outbound request must be recorded to the request_logs table
    with query tokens and authentication headers properly redacted.
    """
    host = local_test_server["host"]
    port = local_test_server["port"]

    client = AuditedNetworkClient(
        job_id="00000000-0000-0000-0000-000000000001",
        assessment_id="00000000-0000-0000-0000-000000000002",
        allowed_lab_scopes=[host, "127.0.0.1"],
        session_factory=TestSessionLocal,
    )

    resp = await client.get(
        f"http://{host}:{port}/secret-leak?token=TopSecretToken123&action=probe",
        headers={"Authorization": "Bearer MySuperSecretBearerToken"},
    )
    assert resp.status_code == 200

    # Query request_logs
    async with TestSessionLocal() as session:
        stmt = (
            select(RequestLog)
            .where(RequestLog.job_id == "00000000-0000-0000-0000-000000000001")
            .order_by(RequestLog.timestamp.desc())
        )
        res = await session.execute(stmt)
        log_entry = res.scalars().first()

        assert log_entry is not None
        assert "TopSecretToken123" not in log_entry.url
        assert "[REDACTED]" in log_entry.url
        assert "action=probe" in log_entry.url

        if log_entry.headers:
            assert log_entry.headers.get("Authorization") == "[REDACTED]"
            assert "MySuperSecretBearerToken" not in str(log_entry.headers)


@pytest.mark.asyncio
async def test_tcp_helper_ssrf_blocked():
    """Verifies open_audited_tcp_stream enforces SSRF rules."""
    with pytest.raises(SSRFBlockedError):
        await open_audited_tcp_stream(
            host="169.254.169.254",
            port=80,
            allowed_lab_scopes=[],
        )
