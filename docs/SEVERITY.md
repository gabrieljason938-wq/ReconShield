# ReconShield Severity Classification Rubric

ReconShield classifies security findings using a transparent, deterministic rubric based on CVSS v3.1 base metrics, exploitability indicators (including CISA KEV), and direct business risk.

---

## Severity Levels

| Severity | CVSS v3.1 Range | Description & Business Impact | Examples |
|---|---|---|---|
| **CRITICAL** | 9.0 – 10.0 | High-confidence remote code execution, unauthenticated exposure of sensitive files (.env, private keys), or active CISA KEV weaponization. Requires immediate intervention. | Exposed `.env` file with database credentials; critical unauthenticated RCE CVE; missing SSL certificate on transactional endpoint. |
| **HIGH** | 7.0 – 8.9 | Exposed administrative or database ports to public internet, wildcard CORS with credentials, significant path traversal, or severely outdated core components. | MySQL/PostgreSQL/Redis port exposed to 0.0.0.0; CORS wildcard with credentials enabled; expired TLS certificate. |
| **MEDIUM** | 4.0 – 6.9 | Missing essential defensive headers, insecure cookie flags on session identifiers, deprecated TLS protocols, or potential CVEs subject to OS backporting. | Missing Content-Security-Policy or X-Frame-Options; Session cookie missing `Secure` or `HttpOnly`; TLS 1.0/1.1 accepted by server. |
| **LOW** | 0.1 – 3.9 | Minor defense-in-depth omissions, missing HSTS preload, or verbose version banners without known exploitable vulnerabilities. | Server banner disclosing minor version; missing Permissions-Policy header; HSTS max-age less than 6 months. |
| **INFO** | 0.0 | Informational observations, operational telemetry, or verified security controls functioning correctly. | Standard robots.txt detected; DNSSEC records verified; security.txt presence confirmed. |

---

## Honesty & Confidence Matrix

ReconShield maintains a strict distinction between observed reality and inferred risk:

- **CONFIRMED**: Directly observed evidence without conjecture (e.g. HTTP response header returned, port connection accepted, certificate expired).
- **POTENTIAL**: Inferred from banners or version strings without intrusive exploitation testing (e.g., CVE matching against local intelligence). Findings explicitly include an honesty disclaimer documenting possible Linux OS package backporting.
