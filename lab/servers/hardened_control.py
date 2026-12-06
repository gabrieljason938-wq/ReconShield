"""
ReconShield Test Lab: Hardened Control Server
Ports:
- HTTP 8082: Permanent redirect (301) to HTTPS 8444
- HTTPS 8444: Hardened HTTPS with full security headers, valid TLS cert, strict cookies, standard files

Implements modern security baseline:
- Content-Security-Policy: default-src 'self'
- Strict-Transport-Security: max-age=31536000; includeSubDomains; preload
- X-Frame-Options: DENY
- X-Content-Type-Options: nosniff
- Referrer-Policy: strict-origin-when-cross-origin
- Permissions-Policy: camera=(), microphone=(), geolocation=()
- Cross-Origin-Opener-Policy: same-origin
- Cross-Origin-Resource-Policy: same-origin
- Version headers suppressed (Server: WebServer, no X-Powered-By)
- Secure, HttpOnly, SameSite=Strict cookies
- Security.txt present and valid
"""

import http.server
import os
from pathlib import Path
import ssl
import sys
import tempfile
import threading

# Add lab servers path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from cert_helper import generate_test_cert_and_key

HTTP_PORT = 8082
HTTPS_PORT = 8444

HARDENED_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="utf-8">
    <title>Hardened Control Service</title>
</head>
<body>
    <h1>Hardened Control Portal</h1>
    <p>Zero known vulnerabilities. Verified defensive controls active.</p>
</body>
</html>
"""

SECURITY_TXT = """Contact: mailto:security@reconshield.local
Expires: 2028-12-31T23:59:59.000Z
Preferred-Languages: en
Canonical: https://hardened.reconshield.local/.well-known/security.txt
Policy: https://hardened.reconshield.local/security-policy
"""


class HTTPRedirectHandler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        host = self.headers.get("Host", f"hardened.reconshield.local:{HTTP_PORT}").split(":")[0]
        target = f"https://{host}:{HTTPS_PORT}{self.path}"
        self.send_response(301)
        self.send_header("Location", target)
        self.send_header("Connection", "close")
        self.end_headers()

    def do_HEAD(self):
        self.do_GET()

    def log_message(self, format, *args):
        pass


class HardenedHTTPSHandler(http.server.BaseHTTPRequestHandler):
    server_version = "WebServer"
    sys_version = ""

    def _set_hardened_headers(self, status: int = 200, content_type: str = "text/html"):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Server", "WebServer")
        self.send_header("Strict-Transport-Security", "max-age=31536000; includeSubDomains; preload")
        self.send_header("Content-Security-Policy", "default-src 'self'")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "strict-origin-when-cross-origin")
        self.send_header("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        self.send_header("Cross-Origin-Opener-Policy", "same-origin")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("Access-Control-Allow-Origin", "https://hardened.reconshield.local")
        self.send_header("Set-Cookie", "session_auth=secure_token_98765; Path=/; Secure; HttpOnly; SameSite=Strict")
        self.end_headers()

    def do_GET(self):
        path = self.path.split("?")[0]
        if path in ("/", "/index.html"):
            self._set_hardened_headers(200, "text/html")
            self.wfile.write(HARDENED_HTML.encode("utf-8"))
        elif path in ("/.well-known/security.txt", "/security.txt"):
            self._set_hardened_headers(200, "text/plain")
            self.wfile.write(SECURITY_TXT.encode("utf-8"))
        elif path == "/robots.txt":
            self._set_hardened_headers(200, "text/plain")
            self.wfile.write(b"User-agent: *\nDisallow: /admin/\nSitemap: https://hardened.reconshield.local/sitemap.xml\n")
        elif path == "/sitemap.xml":
            self._set_hardened_headers(200, "application/xml")
            self.wfile.write(b"<urlset xmlns=\"http://www.sitemaps.org/schemas/sitemap/0.9\"><url><loc>https://hardened.reconshield.local/</loc></url></urlset>")
        else:
            # Generic 404 with hardened headers and zero disclosure
            self._set_hardened_headers(404, "application/json")
            self.wfile.write(b'{"error": "Not Found", "status": 404}')

    def do_HEAD(self):
        path = self.path.split("?")[0]
        if path in ("/", "/index.html", "/.well-known/security.txt", "/robots.txt", "/sitemap.xml"):
            self._set_hardened_headers(200)
        else:
            self._set_hardened_headers(404)

    def log_message(self, format, *args):
        pass


def run_control_servers(http_port: int = HTTP_PORT, https_port: int = HTTPS_PORT):
    cert_pem, key_pem = generate_test_cert_and_key(
        hostname="hardened.reconshield.local",
        expired=False,
        self_signed=True,
    )

    with tempfile.NamedTemporaryFile("wb", delete=False) as cert_file, tempfile.NamedTemporaryFile("wb", delete=False) as key_file:
        cert_file.write(cert_pem)
        key_file.write(key_pem)
        cert_path = cert_file.name
        key_path = key_file.name

    try:
        # HTTP redirect server
        http_server = http.server.HTTPServer(("", http_port), HTTPRedirectHandler)
        http_thread = threading.Thread(target=http_server.serve_forever, daemon=True)
        http_thread.start()
        print(f"[*] Hardened HTTP Redirect server listening on port {http_port} -> HTTPS {https_port}")

        # HTTPS server
        https_server = http.server.HTTPServer(("", https_port), HardenedHTTPSHandler)
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.load_cert_chain(certfile=cert_path, keyfile=key_path)
        https_server.socket = ctx.wrap_socket(https_server.socket, server_side=True)
        print(f"[*] Hardened HTTPS Control server listening on port {https_port}...")
        https_server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping hardened control servers.")
    finally:
        for p in (cert_path, key_path):
            if os.path.exists(p):
                os.remove(p)


if __name__ == "__main__":
    h_port = int(sys.argv[1]) if len(sys.argv) > 1 else HTTP_PORT
    hs_port = int(sys.argv[2]) if len(sys.argv) > 2 else HTTPS_PORT
    run_control_servers(h_port, hs_port)
