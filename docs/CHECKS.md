# ReconShield Security Assessment Checks Reference

ReconShield operates strictly as an **authorized-only, non-intrusive security assessment engine**. Every outbound network request routes through a single audited network client (`AuditedNetworkClient`) enforcing strict anti-SSRF protections, DNS-pinning, per-target rate limiting, timeout management, and scope verification.

**Non-Intrusive Engine Commitments:**
- **Zero Exploit/Payload Policy:** No check attempts vulnerability exploitation, SQL injection, cross-site scripting payloads, authentication bypass, path traversal attacks, brute-force attacks, or denial-of-service stress testing.
- **Benign Methods Only:** Network plugins use standard HTTP `GET` and `HEAD` methods, standard TLS handshakes, or standard DNS queries only.
- **No Sensitive Data Retention:** Cookie values, file bodies, and internal crash dumps are redacted or discarded; only non-sensitive signatures, status codes, and headers are captured in evidence.
- **Fixed Path Allowlist:** Sensitive path verification evaluates a fixed, code-defined set of at most 10 paths (not user-configurable, no dictionary/wordlist scanning).

---

## Plugin Architecture & Interface

All assessment checks extend `BaseCheckPlugin` in `backend/app/engine/plugins/base.py`:

```python
class BaseCheckPlugin(ABC):
    name: str
    description: str
    category: str

    async def run(self, target: str, client: AuditedNetworkClient) -> CheckObservation: ...
```

Each check returns a standardized `CheckObservation`:
- `status`: `"PASS"`, `"FINDING"`, `"ERROR"`, or `"SKIP"`
- `passed`: `bool`
- `evidence`: Structured, redacted JSON-serializable dictionary
- `findings`: List of `FindingDraft` items detailing observed security issues
- **Fault Containment:** Unhandled network timeouts, connection drops, or parse exceptions are isolated to the specific check and yield an `"ERROR"` observation without crashing the pipeline.

---

## Index of Security Checks

| # | Check Name | Plugin Class | Module File | Category | Methods Used |
|---|------------|--------------|-------------|----------|--------------|
| 1 | HTTP to HTTPS Redirect | `HttpToHttpsRedirectPlugin` | `backend/app/engine/plugins/http_redirect.py` | `TRANSPORT_SECURITY` | `GET` |
| 2 | TLS Certificate Validation | `TlsCertificatePlugin` | `backend/app/engine/plugins/tls_certificate.py` | `CRYPTOGRAPHY` | TLS Handshake |
| 3 | TLS Protocol Support | `TlsProtocolPlugin` | `backend/app/engine/plugins/tls_protocol.py` | `CRYPTOGRAPHY` | TLS Handshake |
| 4 | HSTS Configuration | `HstsPlugin` | `backend/app/engine/plugins/hsts.py` | `HTTP_HEADERS` | `GET` |
| 5 | Mixed Content Indicators | `MixedContentPlugin` | `backend/app/engine/plugins/mixed_content.py` | `CONTENT_SECURITY` | `GET` |
| 6 | Security Headers | `SecurityHeadersPlugin` | `backend/app/engine/plugins/security_headers.py` | `HTTP_HEADERS` | `GET` |
| 7 | Cookie Security | `CookieSecurityPlugin` | `backend/app/engine/plugins/cookies.py` | `HTTP_HEADERS` | `GET` |
| 8 | Information Disclosure | `InformationDisclosurePlugin` | `backend/app/engine/plugins/information_disclosure.py` | `INFORMATION_DISCLOSURE` | `HEAD`, `GET` |
| 9 | CORS Configuration | `CorsCheckPlugin` | `backend/app/engine/plugins/cors_check.py` | `ACCESS_CONTROL` | `GET` |
| 10 | Standard & Sensitive Files | `StandardFilesPlugin` | `backend/app/engine/plugins/standard_files.py` | `INFORMATION_DISCLOSURE` | `GET` |
| 11 | Cache & Directory Listing | `CacheAndListingPlugin` | `backend/app/engine/plugins/cache_and_listing.py` | `CONFIGURATION` | `GET` |

---

## Detailed Check Specifications

### 1. HTTP to HTTPS Redirect (`http_to_https_redirect`)
- **Plugin:** `HttpToHttpsRedirectPlugin`
- **Method:** `GET http://<host>/` with `follow_redirects=False`.
- **Observation:** Checks whether cleartext HTTP redirects to HTTPS, and verifies if the redirection code is permanent (`301` / `308`).
- **Findings:**
  - *No HTTP to HTTPS Redirect* (MEDIUM, CVSS 5.3, CWE-319): Plain HTTP serves content without redirecting to HTTPS.
  - *Non-Permanent HTTP to HTTPS Redirect* (LOW, CVSS 3.1, CWE-319): Redirect uses temporary `302`/`307` instead of permanent `301`/`308`.
- **Evidence:** `status_code`, `location_header`, `redirects_to_https`, `permanent`.
- **Payload Proof:** Only requests the root resource over standard HTTP with no parameters or payloads.

### 2. TLS Certificate Validation (`tls_certificate`)
- **Plugin:** `TlsCertificatePlugin`
- **Method:** Establishes a TLS stream connection using `AuditedNetworkClient.get_certificate_info()`.
- **Observation:** Examines leaf certificate attributes: expiry date, days until expiry, subject/SAN match against hostname, self-signed status, certificate chain validity, signature algorithm, and key length.
- **Findings:**
  - *Expired SSL/TLS Certificate* (CRITICAL, CVSS 9.1, CWE-295)
  - *SSL/TLS Certificate Expiring Soon (≤14 days)* (MEDIUM, CVSS 5.3, CWE-295)
  - *SSL/TLS Certificate Expiring Soon (≤30 days)* (LOW, CVSS 3.1, CWE-295)
  - *SSL/TLS Certificate Hostname Mismatch* (HIGH, CVSS 7.4, CWE-297)
  - *Untrusted or Invalid SSL/TLS Certificate Chain* (HIGH, CVSS 7.4, CWE-295)
  - *Self-Signed SSL/TLS Certificate in Use* (HIGH, CVSS 7.4, CWE-295)
  - *Weak SSL/TLS Certificate Signature Algorithm* (MEDIUM, CVSS 5.9, CWE-327, e.g., SHA-1/MD5)
  - *Insufficient RSA Key Length (<2048 bits)* (MEDIUM, CVSS 5.3, CWE-326)
- **Evidence:** `subject`, `issuer`, `not_before`, `not_after`, `days_until_expiry`, `is_expired`, `is_self_signed`, `key_size_bits`, `signature_algorithm`.
- **Payload Proof:** Employs standard client hello TLS handshake; extracts X.509 ASN.1 certificate structures without sending application-layer traffic.

### 3. TLS Protocol Support (`tls_protocol_support`)
- **Plugin:** `TlsProtocolPlugin`
- **Method:** Individual TLS handshakes with protocol configurations constrained to TLS 1.0, TLS 1.1, TLS 1.2, and TLS 1.3 via `AuditedNetworkClient.test_tls_version()`.
- **Observation:** Identifies deprecated or obsolete cryptographic protocol support accepted by the target.
- **Findings:**
  - *Deprecated Protocol Supported: TLS 1.0* (HIGH, CVSS 7.5, CWE-326)
  - *Deprecated Protocol Supported: TLS 1.1* (MEDIUM, CVSS 5.3, CWE-326)
- **Evidence:** `tls_1_0_supported`, `tls_1_1_supported`, `tls_1_2_supported`, `tls_1_3_supported`.
- **Payload Proof:** Uses standard SSL/TLS ClientHello negotiation; sends zero application data or cipher brute-force sequences.

### 4. HSTS Inspection (`hsts_inspection`)
- **Plugin:** `HstsPlugin`
- **Method:** `GET https://<host>/` with `follow_redirects=True`.
- **Observation:** Parses the `Strict-Transport-Security` response header. Evaluates `max-age` duration, `includeSubDomains`, and `preload` eligibility.
- **Findings:**
  - *Missing Strict-Transport-Security (HSTS) Header* (MEDIUM, CVSS 5.3, CWE-523)
  - *Malformed HSTS max-age Directive* (MEDIUM, CVSS 4.3, CWE-523)
  - *HSTS Header Has max-age Set to Zero* (MEDIUM, CVSS 5.0, CWE-523)
  - *HSTS Header Has Short max-age Duration (<180 days)* (LOW, CVSS 3.1, CWE-523)
  - *Incomplete HSTS Preload Configuration* (LOW, CVSS 2.6, CWE-523)
- **Evidence:** `header_present`, `header_value`, `max_age`, `includeSubDomains`, `preload`.
- **Payload Proof:** Standard GET request observing response headers only.

### 5. Mixed Content Indicators (`mixed_content_indicator`)
- **Plugin:** `MixedContentPlugin`
- **Method:** `GET https://<host>/` with `follow_redirects=True`.
- **Observation:** Parses HTML body with an event-driven `HTMLParser` to detect subresources loaded via cleartext `http://`.
- **Findings:**
  - *Active Mixed Content Detected in HTTPS Page* (HIGH, CVSS 7.4, CWE-311): `<script>`, `<link rel="stylesheet">`, `<iframe>`, `<object>` with `http://`.
  - *Passive Mixed Content Detected in HTTPS Page* (LOW, CVSS 3.7, CWE-311): `<img>`, `<audio>`, `<video>`, `<source>` with `http://`.
- **Evidence:** `mixed_resources` list containing element tag, attribute, and insecure URL.
- **Payload Proof:** Normal browser-like page retrieval; does not follow subresource links or inject tags.

### 6. Security Headers (`security_headers`)
- **Plugin:** `SecurityHeadersPlugin`
- **Method:** Single `GET` to target root URL.
- **Observation:** Audits core defensive HTTP response headers:
  - `Content-Security-Policy`: Missing (HIGH) or contains `'unsafe-inline'`, `'unsafe-eval'`, `*` (MEDIUM).
  - Clickjacking Protection: Missing `X-Frame-Options` and missing `frame-ancestors` in CSP (MEDIUM).
  - `X-Content-Type-Options`: Missing or not `nosniff` (LOW).
  - `Referrer-Policy`: Missing (LOW).
  - `Permissions-Policy`: Missing (INFO).
  - `Cross-Origin-Opener-Policy`: Missing (LOW).
  - `Cross-Origin-Resource-Policy`: Missing (INFO).
- **Evidence:** Dictionary of observed security header values.
- **Payload Proof:** Issues a single unadorned `GET /` request without custom parameters, body, or Origin header.

### 7. Cookie Security (`cookie_security`)
- **Plugin:** `CookieSecurityPlugin`
- **Method:** Single `GET` to target root URL.
- **Observation:** Inspects `Set-Cookie` response headers for missing security flags:
  - Missing `Secure` attribute on cookies (MEDIUM, CVSS 5.3, CWE-614)
  - Missing `HttpOnly` attribute on cookies (MEDIUM, CVSS 5.3, CWE-1004)
  - Missing or permissive `SameSite` attribute (LOW, CVSS 3.1, CWE-352)
- **Evidence:** `cookies` array with `{name, secure, httponly, samesite}`. **Cookie values are strictly redacted and never logged or stored.**
- **Payload Proof:** Standard page view; records only headers returned by the server.

### 8. Information Disclosure (`information_disclosure`)
- **Plugin:** `InformationDisclosurePlugin`
- **Method:**
  - `HEAD /` to observe `Server` and `X-Powered-By` headers.
  - Single `GET` to a fixed probe path (`/__reconshield_probe_404__`) with `follow_redirects=False`.
- **Observation:**
  - Detects version strings/digits in `Server` and `X-Powered-By` headers.
  - Detects technology stack-trace signatures (Python, Java, PHP, Spring, C#/.NET) on the probe path.
  - Detects verbose HTTP 500 error responses.
- **Findings:**
  - *Server Version Disclosed in Header* (MEDIUM, CVSS 5.3, CWE-200)
  - *Technology Version Disclosed via X-Powered-By Header* (MEDIUM, CVSS 5.3, CWE-200)
  - *Verbose Error Page Discloses Stack Trace* (MEDIUM, CVSS 5.3, CWE-209)
  - *Verbose HTTP 500 Error Page* (LOW, CVSS 3.1, CWE-209)
- **Evidence:** Header values, matched signature token, and short sanitized snippet (≤100 chars with filesystem paths and string literals redacted). **Full error response bodies are never stored.**
- **Payload Proof:** Fixed 404-triggering path only; contains no SQL, XSS, or traversal metacharacters.

### 9. CORS Configuration (`cors_check`)
- **Plugin:** `CorsCheckPlugin`
- **Method:** Single `GET` to target root URL.
- **Observation:** Passively examines `Access-Control-Allow-Origin` (ACAO) and `Access-Control-Allow-Credentials` (ACAC).
- **Findings:**
  - *CORS Wildcard Origin with Credentials Allowed* (HIGH, CVSS 8.1, CWE-942): `ACAO: *` combined with `ACAC: true`.
  - *CORS Wildcard Origin Allowed* (MEDIUM, CVSS 5.3, CWE-942): `ACAO: *` alone.
- **Evidence:** `access-control-allow-origin` and `access-control-allow-credentials` header values.
- **Payload Proof:** Does NOT send an `Origin` header; does NOT attempt cross-origin reflection exploits. Observes default response configuration only.

### 10. Standard Files & Sensitive Paths (`standard_files`)
- **Plugin:** `StandardFilesPlugin`
- **Method:** `GET` requests with `follow_redirects=False` for sensitive paths.
- **Observation:**
  - Standard files (`/robots.txt`, `/security.txt`, `/.well-known/security.txt`, `/sitemap.xml`): Returns INFO findings if accessible.
  - Fixed sensitive path list of at most 10 paths:
    - `/.git/HEAD` (signature: `ref: refs/heads/`)
    - `/.env` (signature: `DB_PASSWORD`, `SECRET_KEY`, etc.)
    - `/.env.local`
    - `/config.php`
    - `/phpinfo.php` (signature: `PHP Version`)
    - `/.htaccess`
    - `/web.config`
    - `/backup.sql`
    - `/admin/`
    - `/.DS_Store`
- **Findings:**
  - *Sensitive File Exposed* (MEDIUM, CVSS 6.5, CWE-200): HTTP 200 with signature match.
  - *Sensitive Path Accessible* (LOW, CVSS 3.1, CWE-200): HTTP 200 without signature match.
  - *Standard File Accessible* (INFO, CWE-200)
- **Evidence:** `path`, `status_code`, `signature_matched` (boolean). **Response body content is NEVER stored in findings or evidence.**
- **Payload Proof:** Fixed, hardcoded path list. No wordlists, no directory fuzzing, no dictionary brute force.

### 11. Cache & Directory Listing (`cache_and_listing`)
- **Plugin:** `CacheAndListingPlugin`
- **Method:** Single `GET` to target root URL.
- **Observation:**
  - Inspects `Cache-Control` header presence. Flags missing header (LOW) or missing `no-store` on application/session-looking pages (INFO).
  - Inspects body for web server directory index markers (`<title>Index of`, `<h1>Index of`, `Parent Directory`).
- **Findings:**
  - *Directory Listing Enabled* (MEDIUM, CVSS 5.3, CWE-548)
  - *Missing Cache-Control Header* (LOW, CVSS 3.1, CWE-525)
  - *Cache-Control Missing 'no-store' on Application Page* (INFO, CWE-525)
- **Evidence:** `cache_control` header value, `content_type`, short directory listing snippet (≤100 chars).
- **Payload Proof:** Standard `GET /` page view; no traversal or directory index manipulation.

---

## Verification & Test Suite

The test suite validates both compliance and safety across all plugins:
- Local asynchronous test servers (`asyncio.Server`) simulate realistic HTTP/HTTPS endpoints serving valid, weak, and missing configurations.
- Method-recording test servers strictly assert that only `GET` and `HEAD` methods are transmitted.
- Unit tests verify redaction controls: asserting cookie values, arbitrary error dumps, and sensitive file bodies never enter evidence or findings.
