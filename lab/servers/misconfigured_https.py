"""
ReconShield Test Lab: Misconfigured HTTPS Server
Port: 8443 (Default)

Serves TLS with an expired, self-signed certificate:
- Subject: CN=misconfigured.reconshield.local
- Certificate status: Expired, Self-signed, Untrusted root
- Protocol: TLS 1.2 and TLS 1.0/1.1 if supported by local openssl
- Missing HSTS header
- Missing security headers
"""

import http.server
import ssl
import sys
import tempfile
import os
from pathlib import Path

# Add lab servers path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from cert_helper import generate_test_cert_and_key

PORT = 8443


class MisconfiguredHTTPSHandler(http.server.BaseHTTPRequestHandler):
    server_version = "Apache/2.4.29 (Ubuntu)"
    sys_version = ""

    def _set_headers(self, status: int = 200, content_type: str = "text/html"):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Server", "Apache/2.4.29 (Ubuntu)")
        # Notice: NO Strict-Transport-Security header
        self.send_header("X-Powered-By", "PHP/7.2.24")
        self.send_header("Set-Cookie", "session_id=legacy_insecure_cookie; Path=/")
        self.end_headers()

    def do_GET(self):
        self._set_headers(200, "text/html")
        self.wfile.write(b"<!DOCTYPE html><html><body><h1>Misconfigured HTTPS Portal</h1></body></html>")

    def do_HEAD(self):
        self._set_headers(200, "text/html")

    def log_message(self, format, *args):
        pass


def run_https_server(port: int = PORT):
    cert_pem, key_pem = generate_test_cert_and_key(
        hostname="misconfigured.reconshield.local",
        expired=True,
        self_signed=True,
    )

    with tempfile.NamedTemporaryFile("wb", delete=False) as cert_file, tempfile.NamedTemporaryFile("wb", delete=False) as key_file:
        cert_file.write(cert_pem)
        key_file.write(key_pem)
        cert_path = cert_file.name
        key_path = key_file.name

    try:
        httpd = http.server.HTTPServer(("", port), MisconfiguredHTTPSHandler)
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.load_cert_chain(certfile=cert_path, keyfile=key_path)
        httpd.socket = context.wrap_socket(httpd.socket, server_side=True)

        print(f"[*] Misconfigured HTTPS Server (Expired Self-Signed Cert) listening on port {port}...")
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping HTTPS server.")
    finally:
        for p in (cert_path, key_path):
            if os.path.exists(p):
                os.remove(p)


if __name__ == "__main__":
    p = int(sys.argv[1]) if len(sys.argv) > 1 else PORT
    run_https_server(p)
