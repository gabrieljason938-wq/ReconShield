"""
ReconShield Test Lab: Misconfigured HTTP Server
Port: 8081 (Default)

Simulates a realistic legacy misconfigured web service:
- Missing critical security headers (CSP, HSTS, X-Frame-Options, X-Content-Type-Options, Referrer-Policy, etc.)
- Verbose Server banner: Apache/2.4.29 (Ubuntu)
- Verbose Technology header: X-Powered-By: PHP/7.2.24
- Permissive CORS: Access-Control-Allow-Origin: * with Access-Control-Allow-Credentials: true
- Insecure Cookies: Set-Cookie without Secure, HttpOnly, SameSite
- Mixed Content reference in root HTML
- Sensitive path exposed: /.git/HEAD
- Verbose error page on /api/error with stack trace
- Missing security.txt
"""

import http.server
import socketserver
import sys

PORT = 8081

HTML_PAGE = """<!DOCTYPE html>
<html>
<head>
    <title>Acme Legacy Portal - Misconfigured</title>
</head>
<body>
    <h1>Welcome to Acme Portal</h1>
    <p>Internal corporate service dashboard.</p>
    <!-- Mixed content reference -->
    <img src="http://insecure.reconshield.local/static/logo.png" alt="Acme Logo" />
</body>
</html>
"""

STACK_TRACE_ERROR = """<!DOCTYPE html>
<html>
<head><title>500 Internal Server Error</title></head>
<body>
<h1>Internal Server Error</h1>
<pre>
Traceback (most recent call last):
  File "/var/www/app/server.py", line 42, in handle_request
    connection = db.connect(host="10.0.0.5", user="root", password="***")
  File "/usr/local/lib/python3.8/site-packages/pymysql/__init__.py", line 94, in Connect
    return Connection(*args, **kwargs)
pymysql.err.OperationalError: (2003, "Can't connect to MySQL server on '10.0.0.5'")
</pre>
<hr>
<i>Apache/2.4.29 (Ubuntu) Server at misconfigured.reconshield.local Port 8081</i>
</body>
</html>
"""


class MisconfiguredHandler(http.server.BaseHTTPRequestHandler):
    server_version = "Apache/2.4.29 (Ubuntu)"
    sys_version = ""

    def _set_misconfigured_headers(self, status: int = 200, content_type: str = "text/html"):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Server", "Apache/2.4.29 (Ubuntu)")
        self.send_header("X-Powered-By", "PHP/7.2.24")
        # Permissive CORS
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Credentials", "true")
        # Insecure Cookie (missing HttpOnly, Secure, SameSite)
        self.send_header("Set-Cookie", "session_id=legacy_sess_998877; Path=/")
        self.end_headers()

    def do_GET(self):
        path = self.path.split("?")[0]
        if path in ("/", "/index.html"):
            self._set_misconfigured_headers(200, "text/html")
            self.wfile.write(HTML_PAGE.encode("utf-8"))
        elif path == "/robots.txt":
            self._set_misconfigured_headers(200, "text/plain")
            self.wfile.write(b"User-agent: *\nDisallow: /admin\nDisallow: /config\n")
        elif path == "/sitemap.xml":
            self._set_misconfigured_headers(200, "application/xml")
            self.wfile.write(b"<urlset xmlns=\"http://www.sitemaps.org/schemas/sitemap/0.9\"><url><loc>http://misconfigured.reconshield.local/</loc></url></urlset>")
        elif path == "/.well-known/security.txt":
            # Deliberately missing security.txt
            self._set_misconfigured_headers(404, "text/html")
            self.wfile.write(b"<h1>404 Not Found</h1>")
        elif path in ("/.git/HEAD", "/.git"):
            # Exposing sensitive .git/HEAD
            self._set_misconfigured_headers(200, "text/plain")
            self.wfile.write(b"ref: refs/heads/master\n")
        elif path in ("/.env", "/config.json"):
            self._set_misconfigured_headers(403, "text/html")
            self.wfile.write(b"<h1>403 Forbidden</h1>")
        elif path == "/api/error" or "deliberately-invalid" in path or "error" in path:
            self._set_misconfigured_headers(500, "text/html")
            self.wfile.write(STACK_TRACE_ERROR.encode("utf-8"))
        else:
            self._set_misconfigured_headers(404, "text/html")
            self.wfile.write(b"<h1>404 Not Found</h1>")

    def do_HEAD(self):
        path = self.path.split("?")[0]
        if path == "/api/error":
            self._set_misconfigured_headers(500, "text/html")
        else:
            self._set_misconfigured_headers(200, "text/html")

    def log_message(self, format, *args):
        # Suppress noisy standard output in automated test runs
        pass


def run_server(port: int = PORT):
    with socketserver.TCPServer(("", port), MisconfiguredHandler) as httpd:
        print(f"[*] Misconfigured HTTP Lab Server listening on port {port}...")
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\nShutting down server.")


if __name__ == "__main__":
    p = int(sys.argv[1]) if len(sys.argv) > 1 else PORT
    run_server(p)
