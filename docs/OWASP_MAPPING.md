# ReconShield Assessment Engine: OWASP Top 10 & CWE Mapping

This document provides a comprehensive mapping between the automated non-intrusive security checks implemented by ReconShield and the industry-standard **OWASP Top 10:2021** categories and **Common Weakness Enumeration (CWE)** taxonomies.

---

## 1. Summary Mapping Table

| ReconShield Engine Check | OWASP Top 10:2021 Category | Primary CWE | Severity | Recommended Remediation |
| :--- | :--- | :--- | :--- | :--- |
| **Permissive CORS with Credentials** | A01:2021 – Broken Access Control | CWE-942: Permissive Cross-Origin Resource Sharing | High | Restrict `Access-Control-Allow-Origin` to trusted explicit origins. Never combine wildcard `*` with `Access-Control-Allow-Credentials: true`. |
| **HTTP-to-HTTPS Redirection Absent** | A02:2021 – Cryptographic Failures | CWE-319: Cleartext Transmission of Sensitive Information | Medium | Enforce permanent HTTP 301/308 redirects from port 80 to HTTPS port 443. |
| **Missing HSTS Header** | A02:2021 – Cryptographic Failures | CWE-523: Unprotected Transport Sports | Medium | Add `Strict-Transport-Security: max-age=31536000; includeSubDomains; preload`. |
| **Expired TLS Certificate** | A02:2021 – Cryptographic Failures | CWE-295: Improper Certificate Validation | High | Renew TLS certificates via automated ACME protocol (e.g. Let's Encrypt). |
| **Self-Signed TLS Certificate** | A02:2021 – Cryptographic Failures | CWE-295: Improper Certificate Validation | High | Deploy certificate issued by a recognized public Certificate Authority (CA). |
| **Weak TLS Protocol (TLS 1.0/1.1)** | A02:2021 – Cryptographic Failures | CWE-326: Inadequate Encryption Strength | Medium | Disable TLS 1.0 and 1.1 in web server configuration; enforce TLS 1.2 and TLS 1.3 only. |
| **Mixed Content References** | A02:2021 – Cryptographic Failures | CWE-311: Missing Encryption of Sensitive Data | Low | Update all subresource references (`<img>`, `<script>`, `<link>`) to use `https://` schemes. |
| **Missing Content-Security-Policy** | A05:2021 – Security Misconfiguration | CWE-693: Protection Mechanism Failure | Medium | Deploy a strict CSP header: `default-src 'self'; script-src 'self'; object-src 'none'`. |
| **Weak CSP (unsafe-inline / unsafe-eval)** | A05:2021 – Security Misconfiguration | CWE-693: Protection Mechanism Failure | Medium | Remove `'unsafe-inline'` and `'unsafe-eval'`; adopt cryptographic nonces or hashes. |
| **Missing X-Frame-Options** | A05:2021 – Security Misconfiguration | CWE-1021: Improper Restriction of Rendered UI Layers | Low | Set `X-Frame-Options: DENY` or use CSP `frame-ancestors 'none'`. |
| **Missing X-Content-Type-Options** | A05:2021 – Security Misconfiguration | CWE-16: Configuration Error | Low | Set `X-Content-Type-Options: nosniff` on all HTTP responses. |
| **Missing Referrer-Policy** | A05:2021 – Security Misconfiguration | CWE-200: Exposure of Sensitive Information | Low | Set `Referrer-Policy: strict-origin-when-cross-origin`. |
| **Missing Permissions-Policy** | A05:2021 – Security Misconfiguration | CWE-693: Protection Mechanism Failure | Low | Set `Permissions-Policy: camera=(), microphone=(), geolocation=()`. |
| **Missing COOP / CORP Headers** | A05:2021 – Security Misconfiguration | CWE-693: Protection Mechanism Failure | Low | Configure `Cross-Origin-Opener-Policy: same-origin` and `Cross-Origin-Resource-Policy: same-origin`. |
| **Insecure Cookie: Missing HttpOnly** | A05:2021 – Security Misconfiguration | CWE-1004: Sensitive Cookie Without 'HttpOnly' Flag | Low | Append `HttpOnly` to all sensitive session and authentication cookie headers. |
| **Insecure Cookie: Missing Secure** | A05:2021 – Security Misconfiguration | CWE-614: Sensitive Cookie in HTTPS Session Without 'Secure' | Low | Append `Secure` flag to ensure cookies are only transmitted over TLS connections. |
| **Insecure Cookie: Missing SameSite** | A05:2021 – Security Misconfiguration | CWE-1275: Sensitive Cookie with Improper SameSite Attribute | Low | Set `SameSite=Lax` or `SameSite=Strict` to mitigate cross-site request forgery. |
| **Exposed Version Banner (Server)** | A05:2021 – Security Misconfiguration | CWE-200: Exposure of Sensitive Information | Low | Suppress detailed server banners (`ServerTokens Prod` in Apache, `server_tokens off;` in Nginx). |
| **Exposed Technology Header (X-Powered-By)** | A05:2021 – Security Misconfiguration | CWE-200: Exposure of Sensitive Information | Low | Remove technology banners (`expose_php = Off` in php.ini, `app.disable('x-powered-by')` in Express). |
| **Verbose Error Stack Trace** | A05:2021 – Security Misconfiguration | CWE-209: Generation of Error Message Containing Sensitive Information | Medium | Disable debug mode in production; implement generic custom error handlers. |
| **Sensitive Path: Exposed /.git Directory** | A05:2021 – Security Misconfiguration | CWE-538: Insertion of Sensitive Information into Externally-Accessible Directory | Critical | Restrict access to `/.git/` and version control folders in web server routing configuration. |
| **Missing security.txt (RFC 9116)** | A05:2021 – Security Misconfiguration | CWE-1059: Incomplete Documentation | Info | Publish `/.well-known/security.txt` containing security contacts and vulnerability disclosure policy. |
| **Outdated Software Component** | A06:2021 – Vulnerable and Outdated Components | CWE-1035: Vulnerable Third Party Component | High / Critical | Upgrade affected software to patched vendor release (accounting for distribution backports). |
| **SSRF Perimeter Defense Gateway** | A10:2021 – Server-Side Request Forgery | CWE-918: Server-Side Request Forgery (SSRF) | High | Intercept outbound requests; block loopback, RFC 1918, link-local, and cloud metadata. |
| **Audit Logging Trail** | A09:2021 – Security Logging and Monitoring Failures | CWE-778: Insufficient Logging | Low | Record immutable audit events for all scan lifecycle and target verification actions. |

---

## 2. Detailed Category Analysis

### A01:2021 – Broken Access Control
- **Engine Observation**: Probes CORS responses for permissive configurations (`Access-Control-Allow-Origin: *` or dynamically reflecting untrusted origins combined with `Access-Control-Allow-Credentials: true`).
- **Impact**: Enables malicious third-party origins to read authenticated responses via cross-origin requests.
- **Verification Non-Intrusiveness**: Evaluated passively by observing headers in normal GET responses; no exploit payloads or forged origins are dispatched.

### A02:2021 – Cryptographic Failures
- **Engine Observation**: Inspects TLS certificates (expiration date, self-signed status, hostname mismatch, weak signature algorithms), verifies protocol handshakes (flagging TLS 1.0 and 1.1), checks for HSTS configuration, and scans HTML content for unencrypted HTTP subresources.
- **Impact**: Cleartext transmission exposes sensitive credentials and session tokens to interception and machine-in-the-middle attacks.

### A05:2021 – Security Misconfiguration
- **Engine Observation**: Systematically evaluates defense-in-depth response headers (CSP, X-Frame-Options, X-Content-Type-Options, Referrer-Policy, Permissions-Policy, COOP, CORP), cookie attributes, verbose error pages, version disclosure banners, and a fixed set of sensitive paths (`/.git/HEAD`).
- **Remediation**: Hardened headers are documented in report appendices with drop-in configuration snippets for Nginx, Apache, and Cloudflare.

### A06:2021 – Vulnerable and Outdated Components
- **Engine Observation**: Extracts software signatures from banners, compares against local CVE advisory definitions, and evaluates affected semantic version ranges.
- **Linux Distribution Context**: Accompanied by prominent advisory notices explaining package backporting practices in Debian, Ubuntu, and Red Hat distributions.

### A10:2021 – Server-Side Request Forgery (SSRF)
- **Engine Defense**: The engine's `AuditedNetworkClient` serves as a reference model for defense against SSRF vulnerabilities. By strictly denying connections to private networks, loopbacks, link-local addresses, and cloud metadata services, and by pinning the validated IP prior to connection, the engine prevents arbitrary internal network enumeration.
