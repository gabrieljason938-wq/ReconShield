"""
Tests for the 6 new ReconShield security-check plugins:
  - SecurityHeadersPlugin
  - CookieSecurityPlugin
  - InformationDisclosurePlugin
  - CorsCheckPlugin
  - StandardFilesPlugin
  - CacheAndListingPlugin

Each test spins up a local HTTP server on 127.0.0.1 (allowed via monkeypatched
ALLOWED_LAB_SCOPES) using the helpers copied from test_stage3_security_checks.py.
Proof-of-no-payload: each handler records the HTTP method and asserts GET / HEAD only.
"""

from __future__ import annotations

import asyncio
from typing import Callable, Dict, List, Tuple

import pytest

from backend.app.core.config import settings
from backend.app.engine.net import AuditedNetworkClient
from backend.app.engine.plugins.cache_and_listing import CacheAndListingPlugin
from backend.app.engine.plugins.cookies import CookieSecurityPlugin
from backend.app.engine.plugins.cors_check import CorsCheckPlugin
from backend.app.engine.plugins.information_disclosure import InformationDisclosurePlugin
from backend.app.engine.plugins.security_headers import SecurityHeadersPlugin
from backend.app.engine.plugins.standard_files import StandardFilesPlugin

# ---------------------------------------------------------------------------
# Local test-server helpers (copied from test_stage3_security_checks.py)
# ---------------------------------------------------------------------------

HandlerFn = Callable[[str, str, Dict[str, str]], Tuple[int, Dict[str, str], bytes]]


async def start_http_server(
    handler_cb: Callable[[str, Dict[str, str]], Tuple[int, Dict[str, str], bytes]],
) -> Tuple[asyncio.Server, int]:
    """Starts a raw HTTP server; handler receives (path, headers) → (status, headers, body)."""
    async def handle_connection(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        try:
            req_line = await reader.readline()
            if not req_line:
                writer.close()
                return
            parts = req_line.decode("utf-8", errors="replace").split()
            # method = parts[0] if len(parts) > 0 else "GET"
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
            status_text = {
                200: "OK", 204: "No Content",
                301: "Moved Permanently", 302: "Found", 308: "Permanent Redirect",
                404: "Not Found", 500: "Internal Server Error",
            }.get(status, "OK")
            resp_headers["Content-Length"] = str(len(body))
            header_lines = [f"HTTP/1.1 {status} {status_text}"]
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


async def start_method_recording_server(
    handler_cb: Callable[[str, str, Dict[str, str]], Tuple[int, Dict[str, str], bytes]],
    recorded_methods: List[str],
) -> Tuple[asyncio.Server, int]:
    """
    Like start_http_server but records request methods.
    handler_cb receives (method, path, headers).
    """
    async def handle_connection(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        try:
            req_line = await reader.readline()
            if not req_line:
                writer.close()
                return
            parts = req_line.decode("utf-8", errors="replace").split()
            method = parts[0] if len(parts) > 0 else "GET"
            path = parts[1] if len(parts) > 1 else "/"
            recorded_methods.append(method)

            headers: Dict[str, str] = {}
            while True:
                line = await reader.readline()
                if not line or line in (b"\r\n", b"\n"):
                    break
                h_line = line.decode("utf-8", errors="replace").strip()
                if ":" in h_line:
                    k, v = h_line.split(":", 1)
                    headers[k.strip().lower()] = v.strip()

            status, resp_headers, body = handler_cb(method, path, headers)
            status_text = {200: "OK", 404: "Not Found", 500: "Internal Server Error"}.get(status, "OK")
            resp_headers["Content-Length"] = str(len(body))
            header_lines = [f"HTTP/1.1 {status} {status_text}"]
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


def _make_client(port: int) -> AuditedNetworkClient:
    return AuditedNetworkClient(
        allowed_lab_scopes=["127.0.0.1", "127.0.0.1:*"],
    )


def _target(port: int) -> str:
    return f"http://127.0.0.1:{port}/"


# ==============================================================================
# SecurityHeadersPlugin
# ==============================================================================


@pytest.mark.asyncio
async def test_security_headers_all_good(monkeypatch: pytest.MonkeyPatch) -> None:
    """
    When all 7 security headers are present and strong, the plugin returns PASS
    with no findings.
    """
    monkeypatch.setattr(settings, "ALLOWED_LAB_SCOPES", list(settings.ALLOWED_LAB_SCOPES) + ["127.0.0.1"])

    def handler(path: str, headers: Dict[str, str]) -> Tuple[int, Dict[str, str], bytes]:
        return 200, {
            "Content-Type": "text/html",
            "Content-Security-Policy": "default-src 'self'",
            "X-Frame-Options": "SAMEORIGIN",
            "X-Content-Type-Options": "nosniff",
            "Referrer-Policy": "strict-origin-when-cross-origin",
            "Permissions-Policy": "geolocation=()",
            "Cross-Origin-Opener-Policy": "same-origin",
            "Cross-Origin-Resource-Policy": "same-origin",
        }, b"<html>OK</html>"

    server, port = await start_http_server(handler)
    try:
        obs = await SecurityHeadersPlugin().run(_target(port), _make_client(port))
        assert obs.status == "PASS"
        assert obs.passed is True
        assert len(obs.findings) == 0
    finally:
        server.close()
        await server.wait_closed()


@pytest.mark.asyncio
async def test_security_headers_all_missing_findings(monkeypatch: pytest.MonkeyPatch) -> None:
    """
    When all security headers are absent, we should get findings for each of the 7 checks.
    """
    monkeypatch.setattr(settings, "ALLOWED_LAB_SCOPES", list(settings.ALLOWED_LAB_SCOPES) + ["127.0.0.1"])

    def handler(path: str, headers: Dict[str, str]) -> Tuple[int, Dict[str, str], bytes]:
        return 200, {"Content-Type": "text/html"}, b"<html>bare</html>"

    server, port = await start_http_server(handler)
    try:
        obs = await SecurityHeadersPlugin().run(_target(port), _make_client(port))
        assert obs.status == "FINDING"
        assert obs.passed is False
        titles = [f.title for f in obs.findings]
        assert any("Content-Security-Policy" in t for t in titles)
        assert any("Clickjacking" in t or "X-Frame-Options" in t for t in titles)
        assert any("X-Content-Type-Options" in t for t in titles)
        assert any("Referrer-Policy" in t for t in titles)
        assert any("Permissions-Policy" in t for t in titles)
        assert any("Cross-Origin-Opener-Policy" in t for t in titles)
        assert any("Cross-Origin-Resource-Policy" in t for t in titles)
    finally:
        server.close()
        await server.wait_closed()


@pytest.mark.asyncio
async def test_security_headers_weak_csp_finding(monkeypatch: pytest.MonkeyPatch) -> None:
    """
    A CSP with 'unsafe-inline' triggers a MEDIUM finding even if the header is present.
    """
    monkeypatch.setattr(settings, "ALLOWED_LAB_SCOPES", list(settings.ALLOWED_LAB_SCOPES) + ["127.0.0.1"])

    def handler(path: str, headers: Dict[str, str]) -> Tuple[int, Dict[str, str], bytes]:
        return 200, {
            "Content-Type": "text/html",
            "Content-Security-Policy": "default-src 'self' 'unsafe-inline'",
            "X-Frame-Options": "SAMEORIGIN",
            "X-Content-Type-Options": "nosniff",
            "Referrer-Policy": "no-referrer",
            "Permissions-Policy": "geolocation=()",
            "Cross-Origin-Opener-Policy": "same-origin",
            "Cross-Origin-Resource-Policy": "same-origin",
        }, b"<html>ok</html>"

    server, port = await start_http_server(handler)
    try:
        obs = await SecurityHeadersPlugin().run(_target(port), _make_client(port))
        assert obs.status == "FINDING"
        csp_findings = [f for f in obs.findings if "Content-Security-Policy" in f.title]
        assert len(csp_findings) == 1
        assert csp_findings[0].severity == "MEDIUM"
        assert "'unsafe-inline'" in str(csp_findings[0].evidence.get("unsafe_directives", []))
    finally:
        server.close()
        await server.wait_closed()


@pytest.mark.asyncio
async def test_security_headers_uses_only_get(monkeypatch: pytest.MonkeyPatch) -> None:
    """Proof that SecurityHeadersPlugin issues only GET requests (no POST, no payloads)."""
    monkeypatch.setattr(settings, "ALLOWED_LAB_SCOPES", list(settings.ALLOWED_LAB_SCOPES) + ["127.0.0.1"])

    recorded: List[str] = []

    def handler(method: str, path: str, headers: Dict[str, str]) -> Tuple[int, Dict[str, str], bytes]:
        return 200, {"Content-Type": "text/html"}, b"<html></html>"

    server, port = await start_method_recording_server(handler, recorded)
    try:
        await SecurityHeadersPlugin().run(_target(port), _make_client(port))
        assert all(m in ("GET", "HEAD") for m in recorded), f"Unexpected methods: {recorded}"
        assert "GET" in recorded
    finally:
        server.close()
        await server.wait_closed()


@pytest.mark.asyncio
async def test_security_headers_unreachable_returns_error(monkeypatch: pytest.MonkeyPatch) -> None:
    """Fault containment: unreachable server → ERROR observation, no crash."""
    monkeypatch.setattr(settings, "ALLOWED_LAB_SCOPES", list(settings.ALLOWED_LAB_SCOPES) + ["127.0.0.1"])
    obs = await SecurityHeadersPlugin().run("http://127.0.0.1:19999/", _make_client(19999))
    assert obs.status == "ERROR"
    assert obs.passed is False


# ==============================================================================
# CookieSecurityPlugin
# ==============================================================================


@pytest.mark.asyncio
async def test_cookie_security_all_flags_pass(monkeypatch: pytest.MonkeyPatch) -> None:
    """Cookies with Secure; HttpOnly; SameSite=Strict → PASS."""
    monkeypatch.setattr(settings, "ALLOWED_LAB_SCOPES", list(settings.ALLOWED_LAB_SCOPES) + ["127.0.0.1"])

    def handler(path: str, headers: Dict[str, str]) -> Tuple[int, Dict[str, str], bytes]:
        return 200, {
            "Content-Type": "text/html",
            "Set-Cookie": "session=REDACTED; Secure; HttpOnly; SameSite=Strict; Path=/",
        }, b"<html></html>"

    server, port = await start_http_server(handler)
    try:
        obs = await CookieSecurityPlugin().run(_target(port), _make_client(port))
        assert obs.status == "PASS"
        assert obs.passed is True
        # Verify cookie value is NOT stored in evidence
        for cookie in obs.evidence.get("cookies", []):
            assert "value" not in cookie
            assert cookie["name"] == "session"
    finally:
        server.close()
        await server.wait_closed()


@pytest.mark.asyncio
async def test_cookie_missing_secure_flag(monkeypatch: pytest.MonkeyPatch) -> None:
    """Cookie without Secure flag → MEDIUM finding."""
    monkeypatch.setattr(settings, "ALLOWED_LAB_SCOPES", list(settings.ALLOWED_LAB_SCOPES) + ["127.0.0.1"])

    def handler(path: str, headers: Dict[str, str]) -> Tuple[int, Dict[str, str], bytes]:
        return 200, {
            "Content-Type": "text/html",
            "Set-Cookie": "token=abc; HttpOnly; SameSite=Lax",
        }, b"<html></html>"

    server, port = await start_http_server(handler)
    try:
        obs = await CookieSecurityPlugin().run(_target(port), _make_client(port))
        assert obs.status == "FINDING"
        secure_findings = [f for f in obs.findings if "Secure" in f.title]
        assert len(secure_findings) == 1
        assert secure_findings[0].severity == "MEDIUM"
    finally:
        server.close()
        await server.wait_closed()


@pytest.mark.asyncio
async def test_cookie_missing_httponly_flag(monkeypatch: pytest.MonkeyPatch) -> None:
    """Cookie without HttpOnly flag → MEDIUM finding."""
    monkeypatch.setattr(settings, "ALLOWED_LAB_SCOPES", list(settings.ALLOWED_LAB_SCOPES) + ["127.0.0.1"])

    def handler(path: str, headers: Dict[str, str]) -> Tuple[int, Dict[str, str], bytes]:
        return 200, {
            "Content-Type": "text/html",
            "Set-Cookie": "pref=dark; Secure; SameSite=Lax",
        }, b"<html></html>"

    server, port = await start_http_server(handler)
    try:
        obs = await CookieSecurityPlugin().run(_target(port), _make_client(port))
        assert obs.status == "FINDING"
        ho_findings = [f for f in obs.findings if "HttpOnly" in f.title]
        assert len(ho_findings) == 1
        assert ho_findings[0].severity == "MEDIUM"
    finally:
        server.close()
        await server.wait_closed()


@pytest.mark.asyncio
async def test_cookie_missing_samesite(monkeypatch: pytest.MonkeyPatch) -> None:
    """Cookie without SameSite attribute → LOW finding."""
    monkeypatch.setattr(settings, "ALLOWED_LAB_SCOPES", list(settings.ALLOWED_LAB_SCOPES) + ["127.0.0.1"])

    def handler(path: str, headers: Dict[str, str]) -> Tuple[int, Dict[str, str], bytes]:
        return 200, {
            "Content-Type": "text/html",
            "Set-Cookie": "csrftoken=xyz; Secure; HttpOnly",
        }, b"<html></html>"

    server, port = await start_http_server(handler)
    try:
        obs = await CookieSecurityPlugin().run(_target(port), _make_client(port))
        assert obs.status == "FINDING"
        ss_findings = [f for f in obs.findings if "SameSite" in f.title]
        assert len(ss_findings) == 1
        assert ss_findings[0].severity == "LOW"
    finally:
        server.close()
        await server.wait_closed()


@pytest.mark.asyncio
async def test_cookie_no_set_cookie_pass(monkeypatch: pytest.MonkeyPatch) -> None:
    """No Set-Cookie headers → PASS (nothing to check)."""
    monkeypatch.setattr(settings, "ALLOWED_LAB_SCOPES", list(settings.ALLOWED_LAB_SCOPES) + ["127.0.0.1"])

    def handler(path: str, headers: Dict[str, str]) -> Tuple[int, Dict[str, str], bytes]:
        return 200, {"Content-Type": "text/html"}, b"<html></html>"

    server, port = await start_http_server(handler)
    try:
        obs = await CookieSecurityPlugin().run(_target(port), _make_client(port))
        assert obs.status == "PASS"
        assert obs.evidence["cookies_found"] == 0
    finally:
        server.close()
        await server.wait_closed()


@pytest.mark.asyncio
async def test_cookie_values_redacted_from_evidence(monkeypatch: pytest.MonkeyPatch) -> None:
    """Cookie values must NEVER appear in evidence."""
    monkeypatch.setattr(settings, "ALLOWED_LAB_SCOPES", list(settings.ALLOWED_LAB_SCOPES) + ["127.0.0.1"])

    def handler(path: str, headers: Dict[str, str]) -> Tuple[int, Dict[str, str], bytes]:
        return 200, {
            "Content-Type": "text/html",
            "Set-Cookie": "sessionid=SUPER_SECRET_VALUE_12345; Path=/",
        }, b"<html></html>"

    server, port = await start_http_server(handler)
    try:
        obs = await CookieSecurityPlugin().run(_target(port), _make_client(port))
        evidence_str = str(obs.evidence)
        assert "SUPER_SECRET_VALUE_12345" not in evidence_str
        findings_str = str([(f.title, f.evidence) for f in obs.findings])
        assert "SUPER_SECRET_VALUE_12345" not in findings_str
    finally:
        server.close()
        await server.wait_closed()


@pytest.mark.asyncio
async def test_cookie_uses_only_get(monkeypatch: pytest.MonkeyPatch) -> None:
    """Proof that CookieSecurityPlugin issues only GET requests."""
    monkeypatch.setattr(settings, "ALLOWED_LAB_SCOPES", list(settings.ALLOWED_LAB_SCOPES) + ["127.0.0.1"])
    recorded: List[str] = []

    def handler(method: str, path: str, headers: Dict[str, str]) -> Tuple[int, Dict[str, str], bytes]:
        return 200, {"Content-Type": "text/html"}, b"<html></html>"

    server, port = await start_method_recording_server(handler, recorded)
    try:
        await CookieSecurityPlugin().run(_target(port), _make_client(port))
        assert all(m == "GET" for m in recorded), f"Unexpected methods: {recorded}"
    finally:
        server.close()
        await server.wait_closed()


# ==============================================================================
# InformationDisclosurePlugin
# ==============================================================================


@pytest.mark.asyncio
async def test_info_disclosure_no_banners_pass(monkeypatch: pytest.MonkeyPatch) -> None:
    """Server header without version + no stack trace → PASS."""
    monkeypatch.setattr(settings, "ALLOWED_LAB_SCOPES", list(settings.ALLOWED_LAB_SCOPES) + ["127.0.0.1"])

    def handler(path: str, headers: Dict[str, str]) -> Tuple[int, Dict[str, str], bytes]:
        resp_hdrs: Dict[str, str] = {"Content-Type": "text/html", "Server": "nginx"}
        if path == "/__reconshield_probe_404__":
            return 404, resp_hdrs, b"Not Found"
        return 200, resp_hdrs, b"<html>Hello</html>"

    server, port = await start_http_server(handler)
    try:
        obs = await InformationDisclosurePlugin().run(_target(port), _make_client(port))
        assert obs.status == "PASS"
        assert obs.passed is True
        assert len(obs.findings) == 0
    finally:
        server.close()
        await server.wait_closed()


@pytest.mark.asyncio
async def test_info_disclosure_server_version_banner(monkeypatch: pytest.MonkeyPatch) -> None:
    """Server header with version digits → MEDIUM finding."""
    monkeypatch.setattr(settings, "ALLOWED_LAB_SCOPES", list(settings.ALLOWED_LAB_SCOPES) + ["127.0.0.1"])

    def handler(path: str, headers: Dict[str, str]) -> Tuple[int, Dict[str, str], bytes]:
        resp_hdrs: Dict[str, str] = {
            "Content-Type": "text/html",
            "Server": "Apache/2.4.51 (Ubuntu)",
        }
        if path == "/__reconshield_probe_404__":
            return 404, resp_hdrs, b"Not Found"
        return 200, resp_hdrs, b"<html>Hi</html>"

    server, port = await start_http_server(handler)
    try:
        obs = await InformationDisclosurePlugin().run(_target(port), _make_client(port))
        assert obs.status == "FINDING"
        banner_findings = [f for f in obs.findings if "Server Version" in f.title]
        assert len(banner_findings) == 1
        assert banner_findings[0].severity == "MEDIUM"
        assert "Apache/2.4.51" in str(banner_findings[0].evidence.get("value", ""))
    finally:
        server.close()
        await server.wait_closed()


@pytest.mark.asyncio
async def test_info_disclosure_stack_trace_finding(monkeypatch: pytest.MonkeyPatch) -> None:
    """Probe path returning Python traceback → MEDIUM finding."""
    monkeypatch.setattr(settings, "ALLOWED_LAB_SCOPES", list(settings.ALLOWED_LAB_SCOPES) + ["127.0.0.1"])

    def handler(path: str, headers: Dict[str, str]) -> Tuple[int, Dict[str, str], bytes]:
        if path == "/__reconshield_probe_404__":
            body = b"<pre>Traceback (most recent call last):\n  File app.py line 42\nKeyError: 'x'</pre>"
            return 500, {"Content-Type": "text/html"}, body
        return 200, {"Content-Type": "text/html"}, b"<html></html>"

    server, port = await start_http_server(handler)
    try:
        obs = await InformationDisclosurePlugin().run(_target(port), _make_client(port))
        assert obs.status == "FINDING"
        trace_findings = [f for f in obs.findings if "Stack Trace" in f.title]
        assert len(trace_findings) == 1
        assert trace_findings[0].severity == "MEDIUM"
        # Evidence should contain only a snippet, not the full page
        snippet = trace_findings[0].evidence.get("snippet", "")
        assert len(snippet) <= 200
    finally:
        server.close()
        await server.wait_closed()


@pytest.mark.asyncio
async def test_info_disclosure_no_full_body_stored(monkeypatch: pytest.MonkeyPatch) -> None:
    """Full response body must NEVER appear in evidence."""
    monkeypatch.setattr(settings, "ALLOWED_LAB_SCOPES", list(settings.ALLOWED_LAB_SCOPES) + ["127.0.0.1"])
    secret = "INTERNAL_SECRET_SHOULD_NOT_LEAK_12345"

    def handler(path: str, headers: Dict[str, str]) -> Tuple[int, Dict[str, str], bytes]:
        if path == "/__reconshield_probe_404__":
            body = (
                b"<pre>Traceback (most recent call last):\n  File app.py line 42\n</pre>\n"
                + (b"<div>padding line</div>\n" * 50)
                + f"<div>Secret: {secret}</div>".encode()
            )
            return 500, {"Content-Type": "text/html"}, body
        return 200, {"Content-Type": "text/html"}, b"<html></html>"

    server, port = await start_http_server(handler)
    try:
        obs = await InformationDisclosurePlugin().run(_target(port), _make_client(port))
        evidence_str = str(obs.evidence) + str([(f.title, f.evidence) for f in obs.findings])
        # Secret string must not be stored verbatim in any evidence field
        assert secret not in evidence_str
    finally:
        server.close()
        await server.wait_closed()


@pytest.mark.asyncio
async def test_info_disclosure_uses_get_and_head_only(monkeypatch: pytest.MonkeyPatch) -> None:
    """Proof that InformationDisclosurePlugin uses only GET and HEAD (no POST)."""
    monkeypatch.setattr(settings, "ALLOWED_LAB_SCOPES", list(settings.ALLOWED_LAB_SCOPES) + ["127.0.0.1"])
    recorded: List[str] = []

    def handler(method: str, path: str, headers: Dict[str, str]) -> Tuple[int, Dict[str, str], bytes]:
        if path == "/__reconshield_probe_404__":
            return 404, {"Content-Type": "text/plain"}, b"Not Found"
        return 200, {"Content-Type": "text/html"}, b"<html></html>"

    server, port = await start_method_recording_server(handler, recorded)
    try:
        await InformationDisclosurePlugin().run(_target(port), _make_client(port))
        assert all(m in ("GET", "HEAD") for m in recorded), f"Unexpected methods: {recorded}"
        assert "GET" in recorded
    finally:
        server.close()
        await server.wait_closed()


# ==============================================================================
# CorsCheckPlugin
# ==============================================================================


@pytest.mark.asyncio
async def test_cors_no_headers_pass(monkeypatch: pytest.MonkeyPatch) -> None:
    """No CORS headers → PASS."""
    monkeypatch.setattr(settings, "ALLOWED_LAB_SCOPES", list(settings.ALLOWED_LAB_SCOPES) + ["127.0.0.1"])

    def handler(path: str, headers: Dict[str, str]) -> Tuple[int, Dict[str, str], bytes]:
        return 200, {"Content-Type": "text/html"}, b"<html></html>"

    server, port = await start_http_server(handler)
    try:
        obs = await CorsCheckPlugin().run(_target(port), _make_client(port))
        assert obs.status == "PASS"
        assert obs.passed is True
        assert len(obs.findings) == 0
    finally:
        server.close()
        await server.wait_closed()


@pytest.mark.asyncio
async def test_cors_wildcard_medium(monkeypatch: pytest.MonkeyPatch) -> None:
    """ACAO: * alone → MEDIUM finding."""
    monkeypatch.setattr(settings, "ALLOWED_LAB_SCOPES", list(settings.ALLOWED_LAB_SCOPES) + ["127.0.0.1"])

    def handler(path: str, headers: Dict[str, str]) -> Tuple[int, Dict[str, str], bytes]:
        return 200, {
            "Content-Type": "application/json",
            "Access-Control-Allow-Origin": "*",
        }, b"{}"

    server, port = await start_http_server(handler)
    try:
        obs = await CorsCheckPlugin().run(_target(port), _make_client(port))
        assert obs.status == "FINDING"
        wc_findings = [f for f in obs.findings if "Wildcard" in f.title]
        assert len(wc_findings) == 1
        assert wc_findings[0].severity == "MEDIUM"
        assert wc_findings[0].cvss_score == 5.3
    finally:
        server.close()
        await server.wait_closed()


@pytest.mark.asyncio
async def test_cors_wildcard_with_credentials_high(monkeypatch: pytest.MonkeyPatch) -> None:
    """ACAO: * + ACAC: true → HIGH finding (CVSS 8.1)."""
    monkeypatch.setattr(settings, "ALLOWED_LAB_SCOPES", list(settings.ALLOWED_LAB_SCOPES) + ["127.0.0.1"])

    def handler(path: str, headers: Dict[str, str]) -> Tuple[int, Dict[str, str], bytes]:
        return 200, {
            "Content-Type": "application/json",
            "Access-Control-Allow-Origin": "*",
            "Access-Control-Allow-Credentials": "true",
        }, b"{}"

    server, port = await start_http_server(handler)
    try:
        obs = await CorsCheckPlugin().run(_target(port), _make_client(port))
        assert obs.status == "FINDING"
        cred_findings = [f for f in obs.findings if "Credentials" in f.title]
        assert len(cred_findings) == 1
        assert cred_findings[0].severity == "HIGH"
        assert cred_findings[0].cvss_score == 8.1
    finally:
        server.close()
        await server.wait_closed()


@pytest.mark.asyncio
async def test_cors_no_origin_injection(monkeypatch: pytest.MonkeyPatch) -> None:
    """
    Proof: CorsCheckPlugin must NOT inject an Origin header in its request.
    The handler records all request headers; we assert no Origin header was sent.
    """
    monkeypatch.setattr(settings, "ALLOWED_LAB_SCOPES", list(settings.ALLOWED_LAB_SCOPES) + ["127.0.0.1"])
    received_headers: List[Dict[str, str]] = []

    def handler(path: str, headers: Dict[str, str]) -> Tuple[int, Dict[str, str], bytes]:
        received_headers.append(dict(headers))
        return 200, {"Content-Type": "text/html"}, b"<html></html>"

    server, port = await start_http_server(handler)
    try:
        await CorsCheckPlugin().run(_target(port), _make_client(port))
        for req_hdrs in received_headers:
            assert "origin" not in req_hdrs, "Plugin injected an Origin header!"
    finally:
        server.close()
        await server.wait_closed()


@pytest.mark.asyncio
async def test_cors_uses_only_get(monkeypatch: pytest.MonkeyPatch) -> None:
    """Proof that CorsCheckPlugin uses only GET requests."""
    monkeypatch.setattr(settings, "ALLOWED_LAB_SCOPES", list(settings.ALLOWED_LAB_SCOPES) + ["127.0.0.1"])
    recorded: List[str] = []

    def handler(method: str, path: str, headers: Dict[str, str]) -> Tuple[int, Dict[str, str], bytes]:
        return 200, {"Content-Type": "text/html"}, b"<html></html>"

    server, port = await start_method_recording_server(handler, recorded)
    try:
        await CorsCheckPlugin().run(_target(port), _make_client(port))
        assert all(m == "GET" for m in recorded), f"Unexpected methods: {recorded}"
    finally:
        server.close()
        await server.wait_closed()


# ==============================================================================
# StandardFilesPlugin
# ==============================================================================


@pytest.mark.asyncio
async def test_standard_files_all_404_pass(monkeypatch: pytest.MonkeyPatch) -> None:
    """All paths return 404 → PASS with no medium/high findings."""
    monkeypatch.setattr(settings, "ALLOWED_LAB_SCOPES", list(settings.ALLOWED_LAB_SCOPES) + ["127.0.0.1"])

    def handler(path: str, headers: Dict[str, str]) -> Tuple[int, Dict[str, str], bytes]:
        return 404, {"Content-Type": "text/plain"}, b"Not Found"

    server, port = await start_http_server(handler)
    try:
        obs = await StandardFilesPlugin().run(_target(port), _make_client(port))
        assert obs.status == "PASS"
        medium_or_higher = [f for f in obs.findings if f.severity in ("MEDIUM", "HIGH", "CRITICAL")]
        assert len(medium_or_higher) == 0
    finally:
        server.close()
        await server.wait_closed()


@pytest.mark.asyncio
async def test_standard_files_git_head_exposed(monkeypatch: pytest.MonkeyPatch) -> None:
    """/.git/HEAD returns 200 with signature 'ref: refs/heads/' → MEDIUM finding."""
    monkeypatch.setattr(settings, "ALLOWED_LAB_SCOPES", list(settings.ALLOWED_LAB_SCOPES) + ["127.0.0.1"])

    def handler(path: str, headers: Dict[str, str]) -> Tuple[int, Dict[str, str], bytes]:
        if path == "/.git/HEAD":
            return 200, {"Content-Type": "text/plain"}, b"ref: refs/heads/main\n"
        return 404, {"Content-Type": "text/plain"}, b"Not Found"

    server, port = await start_http_server(handler)
    try:
        obs = await StandardFilesPlugin().run(_target(port), _make_client(port))
        assert obs.status == "FINDING"
        git_findings = [f for f in obs.findings if "/.git/HEAD" in f.title]
        assert len(git_findings) == 1
        assert git_findings[0].severity == "MEDIUM"
        # Content must NOT be stored
        assert "refs/heads/main" not in str(git_findings[0].evidence)
    finally:
        server.close()
        await server.wait_closed()


@pytest.mark.asyncio
async def test_standard_files_env_accessible_no_signature(monkeypatch: pytest.MonkeyPatch) -> None:
    """/.env returns 200 but no matching signature → LOW finding."""
    monkeypatch.setattr(settings, "ALLOWED_LAB_SCOPES", list(settings.ALLOWED_LAB_SCOPES) + ["127.0.0.1"])

    def handler(path: str, headers: Dict[str, str]) -> Tuple[int, Dict[str, str], bytes]:
        if path == "/.env":
            return 200, {"Content-Type": "text/plain"}, b"# empty env file\n"
        return 404, {"Content-Type": "text/plain"}, b"Not Found"

    server, port = await start_http_server(handler)
    try:
        obs = await StandardFilesPlugin().run(_target(port), _make_client(port))
        env_findings = [f for f in obs.findings if "/.env" in f.title]
        assert len(env_findings) == 1
        assert env_findings[0].severity == "LOW"
        assert env_findings[0].evidence["signature_matched"] is False
    finally:
        server.close()
        await server.wait_closed()


@pytest.mark.asyncio
async def test_standard_files_never_stores_content(monkeypatch: pytest.MonkeyPatch) -> None:
    """File contents must NEVER appear in evidence or findings."""
    monkeypatch.setattr(settings, "ALLOWED_LAB_SCOPES", list(settings.ALLOWED_LAB_SCOPES) + ["127.0.0.1"])
    secret = "DB_PASSWORD=ULTRA_SECRET_XYZ_9999"

    def handler(path: str, headers: Dict[str, str]) -> Tuple[int, Dict[str, str], bytes]:
        if path == "/.env":
            return 200, {"Content-Type": "text/plain"}, secret.encode()
        return 404, {"Content-Type": "text/plain"}, b"Not Found"

    server, port = await start_http_server(handler)
    try:
        obs = await StandardFilesPlugin().run(_target(port), _make_client(port))
        evidence_str = str(obs.evidence) + str([(f.title, f.evidence) for f in obs.findings])
        assert "ULTRA_SECRET_XYZ_9999" not in evidence_str
    finally:
        server.close()
        await server.wait_closed()


@pytest.mark.asyncio
async def test_standard_files_uses_get_only(monkeypatch: pytest.MonkeyPatch) -> None:
    """Proof that StandardFilesPlugin uses only GET requests (no POST)."""
    monkeypatch.setattr(settings, "ALLOWED_LAB_SCOPES", list(settings.ALLOWED_LAB_SCOPES) + ["127.0.0.1"])
    recorded: List[str] = []

    def handler(method: str, path: str, headers: Dict[str, str]) -> Tuple[int, Dict[str, str], bytes]:
        return 404, {"Content-Type": "text/plain"}, b"Not Found"

    server, port = await start_method_recording_server(handler, recorded)
    try:
        await StandardFilesPlugin().run(_target(port), _make_client(port))
        assert all(m == "GET" for m in recorded), f"Unexpected methods: {recorded}"
    finally:
        server.close()
        await server.wait_closed()


# ==============================================================================
# CacheAndListingPlugin
# ==============================================================================


@pytest.mark.asyncio
async def test_cache_good_headers_pass(monkeypatch: pytest.MonkeyPatch) -> None:
    """Cache-Control with no-store present, no directory listing → PASS."""
    monkeypatch.setattr(settings, "ALLOWED_LAB_SCOPES", list(settings.ALLOWED_LAB_SCOPES) + ["127.0.0.1"])

    def handler(path: str, headers: Dict[str, str]) -> Tuple[int, Dict[str, str], bytes]:
        return 200, {
            "Content-Type": "text/html",
            "Cache-Control": "no-store, no-cache, must-revalidate",
        }, b"<html><body>Welcome</body></html>"

    server, port = await start_http_server(handler)
    try:
        obs = await CacheAndListingPlugin().run(_target(port), _make_client(port))
        assert obs.status == "PASS"
        assert obs.passed is True
        medium_or_higher = [f for f in obs.findings if f.severity in ("MEDIUM", "HIGH", "CRITICAL")]
        assert len(medium_or_higher) == 0
    finally:
        server.close()
        await server.wait_closed()


@pytest.mark.asyncio
async def test_cache_missing_header_finding(monkeypatch: pytest.MonkeyPatch) -> None:
    """Missing Cache-Control header → LOW finding."""
    monkeypatch.setattr(settings, "ALLOWED_LAB_SCOPES", list(settings.ALLOWED_LAB_SCOPES) + ["127.0.0.1"])

    def handler(path: str, headers: Dict[str, str]) -> Tuple[int, Dict[str, str], bytes]:
        return 200, {"Content-Type": "text/html"}, b"<html><body>Welcome</body></html>"

    server, port = await start_http_server(handler)
    try:
        obs = await CacheAndListingPlugin().run(_target(port), _make_client(port))
        assert obs.status == "FINDING"
        cc_findings = [f for f in obs.findings if "Cache-Control" in f.title]
        assert len(cc_findings) == 1
        assert cc_findings[0].severity == "LOW"
    finally:
        server.close()
        await server.wait_closed()


@pytest.mark.asyncio
async def test_cache_directory_listing_medium(monkeypatch: pytest.MonkeyPatch) -> None:
    """Response with '<title>Index of' → MEDIUM directory listing finding."""
    monkeypatch.setattr(settings, "ALLOWED_LAB_SCOPES", list(settings.ALLOWED_LAB_SCOPES) + ["127.0.0.1"])

    listing_body = b"""<html><head><title>Index of /</title></head>
<body><h1>Index of /</h1>
<a href="..">Parent Directory</a><br>
<a href="config.php">config.php</a><br>
</body></html>"""

    def handler(path: str, headers: Dict[str, str]) -> Tuple[int, Dict[str, str], bytes]:
        return 200, {
            "Content-Type": "text/html",
            "Cache-Control": "public",
        }, listing_body

    server, port = await start_http_server(handler)
    try:
        obs = await CacheAndListingPlugin().run(_target(port), _make_client(port))
        assert obs.status == "FINDING"
        dir_findings = [f for f in obs.findings if "Directory Listing" in f.title]
        assert len(dir_findings) == 1
        assert dir_findings[0].severity == "MEDIUM"
        # Snippet should be ≤ 100 chars and not store full listing
        snippet = dir_findings[0].evidence.get("snippet", "")
        assert len(snippet) <= 100
        assert "config.php" not in snippet  # full content not stored
    finally:
        server.close()
        await server.wait_closed()


@pytest.mark.asyncio
async def test_cache_uses_only_get(monkeypatch: pytest.MonkeyPatch) -> None:
    """Proof that CacheAndListingPlugin issues only GET requests."""
    monkeypatch.setattr(settings, "ALLOWED_LAB_SCOPES", list(settings.ALLOWED_LAB_SCOPES) + ["127.0.0.1"])
    recorded: List[str] = []

    def handler(method: str, path: str, headers: Dict[str, str]) -> Tuple[int, Dict[str, str], bytes]:
        return 200, {
            "Content-Type": "text/html",
            "Cache-Control": "no-store",
        }, b"<html></html>"

    server, port = await start_method_recording_server(handler, recorded)
    try:
        await CacheAndListingPlugin().run(_target(port), _make_client(port))
        assert all(m == "GET" for m in recorded), f"Unexpected methods: {recorded}"
    finally:
        server.close()
        await server.wait_closed()


@pytest.mark.asyncio
async def test_cache_unreachable_returns_error(monkeypatch: pytest.MonkeyPatch) -> None:
    """Fault containment: unreachable server → ERROR observation, no crash."""
    monkeypatch.setattr(settings, "ALLOWED_LAB_SCOPES", list(settings.ALLOWED_LAB_SCOPES) + ["127.0.0.1"])
    obs = await CacheAndListingPlugin().run("http://127.0.0.1:19998/", _make_client(19998))
    assert obs.status == "ERROR"
    assert obs.passed is False
