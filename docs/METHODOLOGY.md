# ReconShield Assessment Engine: Technical Methodology

## 1. Overview and Core Philosophy

ReconShield is a non-intrusive, authorized-only external security assessment engine designed to provide organizations with actionable visibility into their internet-facing attack surface. Unlike offensive exploit frameworks or aggressive vulnerability scanners, ReconShield adheres strictly to a **passive observation and configuration audit paradigm**:

1. **Non-Intrusive by Design**: The engine never exploits vulnerabilities, injects payloads, fuzzes inputs, brute-forces paths or credentials, attempts authentication bypass, or performs denial-of-service tests.
2. **Authorized-Only Execution**: No network probes beyond preliminary domain DNS queries are dispatched against any host until ownership has been mathematically proven and legally attested.
3. **Single Audited Network Gateway**: Every outbound TCP and HTTP request traverses a single audited client (`AuditedNetworkClient`), enforcing unified rate limiting, IP pinning, secret redaction, and strict zero-trust SSRF defense.

```mermaid
flowchart LR
    A["Target Input"] --> B["Stage 1: enumeration"]
    B --> C["Stage 2: port_scan"]
    C --> D["Stage 3: vulnerability_probe"]
    D --> E["Stage 4: threat_analysis"]
    E --> F["Stage 5: report_generation"]
```

---

## 2. Canonical Stage Architecture & UI Stage Mapping

ReconShield aligns its internal pipeline execution steps, database stage tracking keys (`assessment_steps.step_key`), REST API responses, and frontend UI stage indicators onto a unified schema:

| Stage Index | Internal `step_key` | Display Label / UI Stage Name | Core Functionality |
| :--- | :--- | :--- | :--- |
| **Stage 1** | `enumeration` | **Target Enumeration & Scope Validation** | Target URL normalization, syntax validation, DNS TXT/HTTP verification check, and scope boundary enforcement. |
| **Stage 2** | `port_scan` | **Permitted Domain & Service Discovery** | Non-intrusive service banner discovery across bounded standard ports (`21..8443`) strictly gated by lab-scope rules. |
| **Stage 3** | `vulnerability_probe` | **Security Checks & Header Inspection** | Passive HTTP GET/HEAD evaluation of security headers, cookie flags, CORS policies, TLS cipher negotiation, and standard file paths. |
| **Stage 4** | `threat_analysis` | **Vulnerability Analysis & Correlation** | Technology fingerprinting, CVE correlation against offline database, SemVer evaluation, and distribution backport advisory generation. |
| **Stage 5** | `report_generation` | **Risk Scoring & Report Compilation** | Deterministic 0–100 posture score computation, executive grade assignment, and multi-format export (JSON, PDF, CSV). |

### Strict Scope Boundary Rules for Port Scanning (`port_scan`)
Port scanning and active service discovery are strictly inhibited against standard targets. The `port_scan` execution step runs **ONLY** when all four of the following criteria are simultaneously verified:
1. **Assessment Profile**: Must be set to `EXTENDED_LAB` (`profile == AssessmentProfile.EXTENDED_LAB`).
2. **Target Whitelist**: Target hostname must resolve within `ALLOWED_LAB_SCOPES` (e.g., `*.reconshield.local`).
3. **Ownership Verification**: Target ownership verification status must be verified (`status == AssessmentStatus.VERIFIED` or verified DNS/HTTP challenge).
4. **Engine Configuration**: Extended scanning feature flag must be enabled (`ENGINE_EXTENDED_ENABLED == True`).

If any single condition fails, active port scanning is bypassed, and the engine conducts only authorized passive DNS queries and standard HTTP configuration auditing.

---

## 3. Pipeline Execution Stages Detail

### Stage 1: Target Scope & Ownership Verification
- **Purpose**: Validate target syntax, establish canonical URL normalization, enforce allowed ports (`80, 443, 8080, 8443`), and confirm administrative target control.
- **Verification Methods**:
  1. *Method 1 (DNS TXT Challenge)*: Verifies cryptographic challenge token stored at `_reconshield-verify.<hostname>`.
  2. *Method 2 (HTTP Well-Known File)*: Verifies token stored at `/.well-known/reconshield-verification.txt`.
  3. *Method 3 (Administrative Lab Scope)*: Pre-verified test laboratory whitelist configured in `ALLOWED_LAB_SCOPES`.
- **Safety Boundary**: If a target is unverified, it is recorded as `requires_authorization`. Downstream stages 2 through 5 are completely inhibited.

### Stage 2: DNS Enumeration & Infrastructure Mapping
- **Purpose**: Collect authoritative DNS records and map target perimeter infrastructure without port floods.
- **Queries Executed**: Standard RFC-compliant lookups for `A`, `AAAA`, `CNAME`, `MX`, `TXT`, `NS`, `SOA`, and `CAA` records.
- **DNS Security Validation**: Evaluates DNSSEC status, SPF configuration, DMARC policy presence, and Certificate Authority Authorization (`CAA`) records.
- **Apex Domain Mapping**: Safely identifies sibling infrastructure. Unverified discovered subdomains are tagged as `requires_authorization` and left untouched.

### Stage 3: Extended Service & Web Configuration Discovery
- **Audited Network Gateway**: All connections route through `AuditedNetworkClient` with DNS pinning to prevent DNS rebinding (TOCTOU attacks).
- **Service Discovery**: Connects to a bounded list of standardized service ports (`21, 22, 25, 53, 80, 110, 143, 443, 465, 587, 993, 995, 3306, 5432, 6379, 8080, 8443`). Collects initial greeting banners passively without brute-forcing commands.
- **Web Configuration Audit**:
  - *HTTP-to-HTTPS Redirection*: Evaluates whether plain HTTP requests permanently redirect (301/308) to HTTPS.
  - *TLS Certificate Validation*: Validates chain validity, expiration date, self-signed status, and hostname match.
  - *Protocol Support*: Probes negotiated versions (TLS 1.2, TLS 1.3; flags deprecated TLS 1.0/1.1).
  - *HTTP Security Headers*: Evaluates Content-Security-Policy (CSP), Strict-Transport-Security (HSTS), X-Frame-Options (XFO), X-Content-Type-Options (XCTO), Referrer-Policy, Permissions-Policy, COOP, and CORP.
  - *Cookie Flag Auditing*: Checks for `Secure`, `HttpOnly`, and `SameSite` flags on all `Set-Cookie` headers.
  - *Cross-Origin Resource Sharing (CORS)*: Flags permissive wildcards (`*`) configured with credential reflection.
  - *Standard Metadata Files*: Requests `robots.txt`, `sitemap.xml`, and `/.well-known/security.txt`.
  - *Sensitive Path Detection*: Evaluates a fixed internal list of at most 10 well-known paths (e.g. `/.git/HEAD`, `/.env`) with GET only, recording only the HTTP status and a non-sensitive signature. File bodies are never retrieved or stored.
  - *Mixed Content Detection*: Detects insecure `http://` asset references within the main HTML body.

### Stage 4: Vulnerability Intelligence & CVE Correlation
- **Technology Fingerprinting**: Extracts structured vendor, product, and version signatures from HTTP `Server` headers, `X-Powered-By`, meta generator tags, cookie prefixes, and service greeting banners.
- **Offline Advisory Matching**: Correlates normalized signatures against an offline database of 30+ verified Common Vulnerabilities and Exposures (CVEs) with CVSS v3.1 base metrics.
- **Conservative SemVer Parsing**: Accurately bounds affected version ranges.
- **Linux Distribution Backporting Awareness**: Automatically appends warning advisories to version-derived findings highlighting that distributions (Ubuntu, Debian, RHEL) frequently backport security fixes without incrementing upstream version numbers.

### Stage 5: Executive Risk Scoring & Report Compilation
- **Deterministic Posture Calculation**: Computes a transparent 0–100 security posture score and assigns an executive letter grade (A through F).
- **Multi-Format Reporting**: Generates downloadable artifacts:
  - *Executive PDF Report*: Complete with posture gauge, scope attestation, severity triage, verified controls, and sanitized evidence.
  - *Hardened CSV*: Escaped against spreadsheet formula injection (`=`, `+`, `-`, `@`, `\t`, `\r`).
  - *Structured JSON Snapshot*: Machine-readable schema representing the complete assessment snapshot.

---

## 4. Audited Network Gateway (`AuditedNetworkClient`)

All network I/O is centralized in `backend/app/engine/net.py`:

```mermaid
flowchart TD
    Req["Assessment Probe Request"] --> Client["AuditedNetworkClient"]
    Client --> ScopeCheck{"Target In Scope?"}
    ScopeCheck -- No --> Abort1["Abort: OutOfScope"]
    ScopeCheck -- Yes --> DNS["DNS Resolution with Timeout"]
    DNS --> SSRFCheck{"Private / Loopback / Cloud IP?"}
    SSRFCheck -- Yes --> Abort2["Abort: SSRFBlockedError"]
    SSRFCheck -- No --> Pin["Pin Validated IP (Host & SNI Pinned)"]
    Pin --> RateLimit["Concurrency & Rate Limiter (Token Bucket)"]
    RateLimit --> Execute["Stream Connection"]
    Execute --> BombCheck{"Exceeds 10MB or Cap?"}
    BombCheck -- Yes --> Abort3["Abort: OversizedResponseError"]
    BombCheck -- No --> Redact["Sanitize Secrets (Tokens, Cookies, URLs)"]
    Redact --> Log["Write Request Log to Audit Trail"]
    Log --> Response["Return AuditedResponse"]
```

### Safety Controls Centralized in Gateway:
1. **IP Pinning**: DNS resolution occurs prior to connection. The transport binds directly to the validated IP while maintaining the normalized hostname in TLS SNI and HTTP `Host` headers. This eliminates DNS rebinding TOCTOU attacks.
2. **Zero-Trust SSRF Defense**: Strictly denies loopback (`127.0.0.0/8`, `::1`), RFC 1918 private subnets (`10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`), link-local (`169.254.0.0/16`), cloud metadata services (`169.254.169.254`, `169.254.170.2`, `100.100.100.200`, `fd00:ec2::254`), multicast, and reserved addresses.
3. **Concurrency & Rate Bounds**: Enforces global concurrency caps (max 20), per-job limits (max 5), token-bucket rate limiting (default 5.0 RPS), and overall request budgets (default 100 requests per job).
4. **Decompression Bomb Guard**: Streams incoming decompressed bytes up to a hard ceiling (`10MB`), aborting immediately if compressed payloads expand beyond safe memory bounds.
5. **Secret Redaction**: Recursively strips passwords in URLs, `Authorization: Bearer` tokens, API keys, and session cookies from logged request trails and finding evidence.

---

## 5. Deterministic Posture Scoring Rubric

The security posture score provides an honest, reproducible quantification of an organization's perimeter hygiene:

$$\text{Posture Score} = 100 - \sum \text{Deductions} + \text{Defensive Baseline Bonuses}$$

### Severity Penalties
- **Critical Finding**: 25 points deduction (e.g., exposed `.git` directory, critical remote code execution CVE).
- **High Finding**: 15 points deduction (e.g., outdated component with high CVSS score, permissive CORS with credentials).
- **Medium Finding**: 8 points deduction (e.g., missing CSP, missing HSTS, expired TLS certificate).
- **Low Finding**: 3 points deduction (e.g., missing XFO, missing XCTO, insecure cookie flags).
- **Informational**: 0 points deduction (findings cataloged for asset inventory).

### Category Ceilings & Diminishing Returns
To prevent score skew from duplicate low-severity findings, deductions within individual check categories (e.g. HTTP headers) are capped at 30 points maximum.

### Grade Mapping
- **Grade A**: 90 – 100 (Hardened perimeter; all critical headers and modern TLS active).
- **Grade B**: 80 – 89 (Good defensive baseline; minor header or cookie deficiencies).
- **Grade C**: 70 – 79 (Moderate security posture; multiple missing defensive controls).
- **Grade D**: 60 – 69 (Weak security posture; high-severity findings or multiple outdated components).
- **Grade F**: 0 – 59 (Severely degraded security posture; critical vulnerability or exposed sensitive resources).

*Honesty Threshold*: If fewer than 3 checks are evaluated, the engine displays an explicit `"Not enough data"` status rather than presenting an unverified score.
