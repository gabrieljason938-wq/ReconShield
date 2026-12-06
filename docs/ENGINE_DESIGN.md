# ReconShield Security Assessment Engine — Architecture & Technical Design Document

**Document Version:** 1.0.0  
**Status:** PROPOSED (Awaiting User Approval)  
**Milestone:** Security Assessment Engine Architecture & Pipeline Specification  
**Classification:** Internal Security Architecture / Final-Year Capstone Specification  

---

## 1. Executive Summary & Design Principles

The ReconShield Security Assessment Engine is a **non-intrusive, authorized-only automated assessment framework** designed to identify perimeter misconfigurations, transport layer weaknesses, sensitive header disclosures, and unpatched service versions without degrading target availability or exploiting flaws.

The engine plugs into the existing FastAPI backend via the `AssessmentEngine` protocol (`backend/app/services/assessment_engine.py`) and is controlled through asynchronous database job queues (`assessment_jobs`).

### 1.1 Non-Negotiable Safety Invariants (Engine Hard Rules)

1. **Strictly Non-Intrusive Operation:**  
   The engine **never** exploits vulnerabilities, brute-forces credentials or URL paths, fuzzes input parameters, attempts authentication bypass, injects payloads (e.g., SQLi, XSS, SSRF, command injection), executes denial-of-service/stress sequences, or downloads data beyond what a normal standard HTTP GET/HEAD response returns.
2. **Single Audited Network Gateway:**  
   Every outbound packet or socket must pass through **ONE** centralized, instrumented HTTP network client (`AuditedHttpClient`). Individual check modules are prohibited from creating raw sockets, invoking subprocesses, or creating separate HTTP sessions.
3. **Multi-Stage Authorization & Ownership Verification:**  
   No active packet is dispatched toward a target until:
   - Server-side scope validation has confirmed the target hostname against authorized scopes.
   - User has submitted explicit legal authorization attestation (`authorized: true`).
   - Domain ownership verification (DNS TXT record or `/.well-known/` verification token) has been confirmed for non-lab public targets.
4. **Anti-SSRF Pinned-IP Routing (DNS Rebinding Defense):**  
   All DNS resolution is performed once during initial validation. Outbound HTTP/TLS connections connect **exclusively** to the pre-validated, pinned IP address with the HTTP `Host` header and TLS SNI set to the target hostname. Redirects and downstream connection attempts are strictly re-validated against SSRF blocklists before socket establishment.
5. **Rate Limits & Bandwidth Caps:**  
   Outbound traffic is throttled to configurable rates (default maximum 5 requests/sec, burst cap 10). Response payloads are strictly capped (maximum 512 KB) to prevent response-bomb buffer exhaustion. All traffic identifies as `ReconShield-Security-Auditor/1.0 (+https://reconshield.io/bot; authorized-security-assessment)` in the `User-Agent`.
6. **Deterministic Evidence & Verifiable Confidence:**  
   Every reported finding must store concrete, reproducible evidence (redacted HTTP headers, cipher names, or TLS attributes). The engine classifies confidence deterministically:
   - `CONFIRMED`: Directly observed on the wire (e.g., missing security header, TLS 1.0 cipher accepted, cookie missing `Secure` flag).
   - `POTENTIAL_MATCH`: Inferred from version comparison against local vulnerability databases (e.g., banner reports `Apache/2.4.49`).
   - `UNVERIFIED`: Anomaly detected requiring manual analyst review.
7. **Complete Evidence Secret Redaction:**  
   Stored evidence automatically redacts all cookie values, session tokens, authorization headers, basic auth credentials, and sensitive query parameters before database writes.
8. **Real Persisted Telemetry:**  
   Assessment progress is driven 100% by persisted stage rows in the database (`assessment_steps`). No artificial delays, simulated percentages, or fake progress bars.
9. **Zero Third-Party Scanning:**  
   Assessments are executed exclusively by the local ReconShield runner against local mock services, internal labs, or verified target systems. The engine never invokes external third-party scanning services.

---

## 2. Pipeline Stages Mapped 1:1 to the UI

The frontend assessment progress interface (`src/pages/AssessmentProgressPage.tsx`) visualizes a five-stage progression. The backend assessment engine maps 1:1 to these five stages, recording exact start times, finish times, states, and telemetry messages in a new dedicated database table `assessment_steps`.

```mermaid
flowchart LR
    S1["Stage 1: Validate Target & Scope<br/>(0% - 20%)"] --> S2["Stage 2: Permitted Domain & DNS<br/>(20% - 40%)"]
    S2 --> S3["Stage 3: Security Checks<br/>(40% - 60%)"]
    S3 --> S4["Stage 4: Vulnerability Match<br/>(60% - 80%)"]
    S4 --> S5["Stage 5: Risk & Final Report<br/>(80% - 100%)"]
```

### Stage 1: Validate Target and Scope (`validate_target_and_scope`)
- **UI Key / Label:** `validate_target_and_scope` / `"Validate target and scope"` (Internal key: `enumeration` / `validate_scope`)
- **Progress Contribution:** 0% → 20%
- **Execution Workflow:**
  1. Parse URL syntax, verify scheme (`http` / `https`), reject user credentials (`user:pass@`), and enforce port allowlist (`80`, `443`, `8080`, `8443`).
  2. Resolve DNS A/AAAA records using secure resolver.
  3. Validate all resolved IP addresses against IPv4/IPv6 private ranges, loopbacks, cloud metadata (`169.254.169.254`), and link-local subnets (Anti-SSRF).
  4. Query `assessment_scopes` to confirm target hostname matches authorized scope patterns.
  5. Check `ownership_verifications` to verify cryptographic ownership token on file.
- **Database Rows Written:**
  - `assessment_targets`: Upsert target record with `is_resolved=True`, `pinned_ip`, `resolved_ips` array, and `verification_status='VERIFIED'`.
  - `assessment_steps`: Insert/Update step record (`key="validate_target_and_scope"`, `state="completed"`, `message="Target URL validated, DNS resolved to 93.184.216.34, ownership confirmed"`).
  - `audit_logs`: Insert `ASSESSMENT_TARGET_VALIDATED` action.
  - `assessments`: Update `progress = 20`.

### Stage 2: Collect Permitted Domain and DNS Information (`collect_domain_dns`)
- **UI Key / Label:** `collect_domain_dns` / `"Collect permitted domain and DNS information"` (Internal key: `port_scan` / `domain_dns_recon`)
- **Progress Contribution:** 20% → 40%
- **Execution Workflow:**
  1. Collect public DNS records: A, AAAA, CNAME, MX, TXT (including SPF, DMARC, DKIM pointers), and DNSSEC records.
  2. Check HTTP/HTTPS service availability on allowed target ports (default `80`, `443`) using non-intrusive HEAD/GET requests via `AuditedHttpClient`.
  3. Detect canonical host redirects (e.g., HTTP → HTTPS upgrade check).
  4. Perform passive subdomain enumeration from TLS Certificate Transparency (CT) logs (local cache / non-intrusive API).
  5. **Discovery Boundary Enforcement:** For any newly discovered hostnames:
     - If the hostname falls within an existing verified `AssessmentScope`, mark as `is_in_scope=True`.
     - If the hostname falls outside verified scope, insert into `assets` with `is_in_scope=False`, `status="requires_authorization"`, and **halt all further inspection** on that host.
- **Database Rows Written:**
  - `assets`: Insert newly discovered hostnames and domains (flagging `is_in_scope`).
  - `services`: Insert open HTTP/HTTPS services (`port`, `protocol`, `banner`, `version`).
  - `assessment_steps`: Update step record (`key="collect_domain_dns"`, `state="completed"`, `message="Collected DNS records (A, MX, TXT), identified active HTTPS service on port 443"`).
  - `assessments`: Update `progress = 40`.

### Stage 3: Perform Configured Security Checks (`perform_security_checks`)
- **UI Key / Label:** `perform_security_checks` / `"Perform configured security checks"` (Internal key: `vulnerability_probe` / `security_checks`)
- **Progress Contribution:** 40% → 60%
- **Execution Workflow:**
  1. Retrieve registered check plugins matching the assessment's profile (`BASIC` or `EXTENDED_LAB`).
  2. Instantiate isolated `CheckExecutionContext` with the pinned `AuditedHttpClient`.
  3. Execute checks concurrently up to the configured worker concurrency cap (default 2 concurrent check plugins per target).
  4. Collect `CheckResult` records containing observed metrics, status headers, SSL handshake properties, and raw evidence.
- **Database Rows Written:**
  - `check_results`: Insert row for every executed check plugin (plugin ID, execution duration, status, raw findings, redacted evidence).
  - `assessment_steps`: Update step record (`key="perform_security_checks"`, `state="completed"`, `message="Executed 8 security check plugins: TLS, Headers, Cookies, CORS, Information Disclosure"`).
  - `assessments`: Update `progress = 60`.

### Stage 4: Match Findings Against Supported Vulnerability Data (`match_vulnerabilities`)
- **UI Key / Label:** `match_vulnerabilities` / `"Match findings against supported vulnerability data"` (Internal key: `threat_analysis` / `vulnerability_matching`)
- **Progress Contribution:** 60% → 80%
- **Execution Workflow:**
  1. Iterate over raw check results and normalize observations into standardized finding candidates.
  2. Query local offline `cve_cache` database for observed software versions (e.g., web server banner `nginx/1.18.0`, OpenSSL version) to map applicable CVE IDs.
  3. Assign standardized CVSS v3.1 base metrics (Attack Vector: Network, Privileges Required: None, User Interaction: None/Required, Scope, Confidentiality/Integrity/Availability impacts).
  4. Associate tailored remediation guidance and official security advisory references.
  5. Assign deterministic confidence:
     - Wire-observed header/TLS defects → `confidence="CONFIRMED"`
     - Version banner matching → `confidence="POTENTIAL_MATCH"`
- **Database Rows Written:**
  - `findings`: Insert structured findings (`title`, `severity`, `status='OPEN'`, `confidence`, `cvss_score`, `evidence`, `asset_id`, `service_id`, `assessment_id`).
  - `vulnerability_references`: Insert associated CVEs, references, and affected version metadata.
  - `remediations`: Insert prescriptive remediation notes and resolution recommendations.
  - `assessment_steps`: Update step record (`key="match_vulnerabilities"`, `state="completed"`, `message="Correlated observations: 3 findings mapped with CVSS scores and CVE references"`).
  - `assessments`: Update `progress = 80`.

### Stage 5: Calculate Risk and Prepare Report (`calculate_risk_and_report`)
- **UI Key / Label:** `calculate_risk_and_report` / `"Calculate risk and prepare the report"` (Internal key: `report_generation` / `risk_and_report`)
- **Progress Contribution:** 80% → 100%
- **Execution Workflow:**
  1. Calculate aggregated risk metrics:
     - Severity breakdown: `critical_count`, `high_count`, `medium_count`, `low_count`, `informational_count`.
     - Overall security posture score ($0 - 100$ scale derived from CVSS density).
     - Highest finding severity (`highest_severity`).
  2. Assemble immutable executive JSON report snapshot.
  3. Generate PDF and CSV export artifacts using `ReportService` and persist to secure storage (`/app/data/reports/`).
  4. Finalize assessment lifecycle: transition `Assessment` and `AssessmentJob` to `COMPLETED`.
  5. Dispatch notification to assessor (`NotificationService.create_notification`).
  6. Record audit completion event.
- **Database Rows Written:**
  - `reports`: Insert immutable `Report` row (`report_number`, `summary`, `snapshot`, `findings_count`, `download_url`).
  - `assessments`: Update `status="COMPLETED"`, `progress=100`, `finished_at=utcnow()`, `highest_severity`, finding counts.
  - `assessment_jobs`: Update `status="COMPLETED"`, `finished_at=utcnow()`.
  - `assessment_steps`: Update step record (`key="calculate_risk_and_report"`, `state="completed"`, `message="Final risk scored (Posture: 78/100). Executive PDF and CSV generated."`).
  - `notifications`: Insert notification for user.
  - `audit_logs`: Insert `ASSESSMENT_COMPLETED` action.

---

## 3. Check Plugin Interface & Registry

To ensure modularity and enforce safety invariants, every security check is implemented as a self-contained plugin adhering to a strict abstract interface. Adding a new security check **never requires editing the pipeline runner or orchestrator**.

### 3.1 Plugin Interface Definition

```python
from abc import ABC, abstractmethod
from enum import Enum
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field

class ScanProfile(str, Enum):
    BASIC = "BASIC"
    EXTENDED_LAB = "EXTENDED_LAB"

class FailureBehavior(str, Enum):
    ABORT = "ABORT"               # Fail entire assessment (used only for scope/SSRF breaches)
    WARN_AND_CONTINUE = "WARN"    # Record warning observation and proceed
    SKIP = "SKIP"                 # Mark check skipped and continue

class CheckObservation(BaseModel):
    title: str
    description: str
    severity: Literal["CRITICAL", "HIGH", "MEDIUM", "LOW", "INFO"]
    confidence: Literal["CONFIRMED", "POTENTIAL_MATCH", "UNVERIFIED"]
    cvss_score: Optional[float] = Field(None, ge=0.0, le=10.0)
    cve_id: Optional[str] = None
    evidence: Dict[str, Any]
    remediation: str
    references: List[str] = Field(default_factory=list)

class CheckResult(BaseModel):
    check_id: str
    check_title: str
    status: Literal["SUCCESS", "FAILED", "SKIPPED"]
    duration_ms: int
    observations: List[CheckObservation] = Field(default_factory=list)
    error_message: Optional[str] = None

class SecurityCheckPlugin(ABC):
    """Abstract Base Class for all ReconShield check plugins."""
    id: str
    title: str
    description: str
    profile: ScanProfile
    required_inputs: List[str]
    timeout_seconds: float = 10.0
    failure_behavior: FailureBehavior = FailureBehavior.WARN_AND_CONTINUE

    @abstractmethod
    async def execute(self, ctx: "CheckExecutionContext") -> CheckResult:
        """
        Executes the non-intrusive observation using ctx.http_client.
        MUST NOT create raw sockets, execute external CLIs, or inject payloads.
        """
        ...
```

### 3.2 Dynamic Check Registry

Check plugins are registered using a decorator and stored in a thread-safe registry:

```python
class CheckRegistry:
    _registry: Dict[str, SecurityCheckPlugin] = {}

    @classmethod
    def register(cls, plugin: SecurityCheckPlugin) -> None:
        if plugin.id in cls._registry:
            raise ValueError(f"Check plugin '{plugin.id}' is already registered.")
        cls._registry[plugin.id] = plugin

    @classmethod
    def get_checks_for_profile(cls, profile: ScanProfile) -> List[SecurityCheckPlugin]:
        if profile == ScanProfile.EXTENDED_LAB:
            return list(cls._registry.values())
        # BASIC profile only includes checks explicitly tagged BASIC
        return [chk for chk in cls._registry.values() if chk.profile == ScanProfile.BASIC]

def register_check(cls):
    """Class decorator to register a check plugin."""
    instance = cls()
    CheckRegistry.register(instance)
    return cls
```

---

## 4. Audited Network Client (`AuditedHttpClient`) & Evidence Architecture

### 4.1 Single Audited Network Client
All outbound HTTP traffic is channeled through a single, tightly controlled network client.

```mermaid
flowchart TD
    Check["Security Check Plugin"] --> Client["AuditedHttpClient"]
    Client --> Guard{"Anti-SSRF & Scope Gate"}
    Guard -- "Violation" --> Abort["Immediate Socket Drop & Audit Log"]
    Guard -- "Approved" --> Conn["Pinned IP Custom Async Transport"]
    Conn --> Target[("Target Host<br/>(Pinned IP Only)")]
    Target --> SizeCheck{"Response Size Cap<br/>(Max 512 KB)"}
    SizeCheck -- "Exceeded" --> Truncate["Truncate Body & Flag Capped"]
    SizeCheck -- "Normal" --> Redact["Evidence Redactor"]
    Truncate --> Redact
    Redact --> EvidenceStore[("Encrypted Evidence Store")]
```

Key features of `AuditedHttpClient`:
- **Direct Pinned IP Routing:** Replaces standard socket resolution with `PinnedSocketTransport`. Outbound TLS connections initiate a TCP handshake directly to `target.pinned_ip`, setting TLS SNI to `target.hostname` and the HTTP `Host` header to `target.hostname`.
- **Redirect Re-validation:** If `follow_redirects=True`, every HTTP redirect (`301`, `302`, `307`, `308`) is intercepted before the next request is dispatched. The redirect URL is run through `TargetValidator.validate_target_syntax_and_ssrf()`. If a redirect points to a private IP, cloud metadata IP, or out-of-scope host, the client immediately drops the connection and raises `SSRFRedirectBlockedException`.
- **Response Size Cap:** Uses streaming responses with an upper ceiling of **512 KB**. If the payload exceeds 512 KB, reading stops immediately, closing the connection cleanly.
- **Hard Timeout Bounds:** Connect timeout = 5.0 seconds; Read timeout = 10.0 seconds. Total request timeout = 15.0 seconds.
- **Identifiable User-Agent:** `User-Agent: ReconShield-Security-Auditor/1.0 (+https://reconshield.io/bot; authorized-security-assessment)`
- **Audit Logging:** Logs request method, target URL, resolved IP, response code, round-trip latency, and byte counts into the internal audit log.

### 4.2 Evidence Schema & Secret Redaction Rules

Evidence must be transparent, verifiable, and free of sensitive client/server credentials.

#### Evidence Schema Format
```json
{
  "observed_at": "2026-11-16T18:40:02.124Z",
  "check_id": "chk_http_security_headers",
  "request": {
    "method": "GET",
    "url": "https://target.reconshield.internal/",
    "pinned_ip": "10.10.10.50",
    "headers": {
      "User-Agent": "ReconShield-Security-Auditor/1.0 (+https://reconshield.io/bot)",
      "Accept": "*/*"
    }
  },
  "response": {
    "status_code": 200,
    "headers": {
      "Content-Type": "text/html; charset=UTF-8",
      "Server": "nginx/1.18.0",
      "Set-Cookie": "[REDACTED_COOKIE_VALUE]; Path=/; HttpOnly"
    },
    "body_snippet": "<!DOCTYPE html><html><head><title>Dashboard</title>..."
  },
  "metric": {
    "header_inspected": "Strict-Transport-Security",
    "status": "MISSING",
    "detail": "HTTP Strict Transport Security (HSTS) header was not present in the HTTP response."
  }
}
```

#### Automated Redaction Rules
Before writing to `findings.evidence` or `check_results.raw_evidence`:
1. **Cookies:** All `Set-Cookie` and `Cookie` values are replaced with `[REDACTED_COOKIE]`, preserving only flags (`HttpOnly`, `Secure`, `SameSite=Lax`).
2. **Authorization Headers:** Any header named `Authorization`, `Proxy-Authorization`, `X-Api-Key`, `Api-Key`, or `X-Auth-Token` is replaced with `[REDACTED]`.
3. **URL Credentials:** Any userinfo present in redirected URLs (`http://user:password@host/`) has credentials stripped to `http://[REDACTED]@host/`.
4. **JWT Tokens:** Regular expression scanning detects and masks inline JWT strings (`eyJ...`) with `[REDACTED_JWT]`.

---

## 5. Job Lifecycle, Heartbeats & Stale-Job Recovery

### 5.1 State Machine

```mermaid
stateDiagram-v2
    [*] --> QUEUED: User Starts Assessment
    QUEUED --> CLAIMED: Runner Claims Job
    CLAIMED --> RUNNING: Engine Pipeline Starts
    RUNNING --> CANCELLING: User Clicks Cancel
    CANCELLING --> CANCELLED: Pipeline Aborted & Cleaned Up
    RUNNING --> COMPLETED: All 5 Stages Succeeded
    RUNNING --> FAILED: Check Error / Heartbeat Timeout
    CLAIMED --> FAILED: Worker Crashed Before Run
    COMPLETED --> [*]
    FAILED --> [*]
    CANCELLED --> [*]
```

### 5.2 Heartbeat & Stale Job Recovery Mechanism
- **Heartbeat Rate:** While an `AssessmentJob` is in `RUNNING` or `CLAIMED` status, the runner background loop updates `last_heartbeat_at = datetime.now(timezone.utc)` every **10 seconds** in `assessment_jobs`.
- **Stale Threshold:** 60 seconds without a heartbeat.
- **Watchdog Sweeper:** A periodic recovery task (running in the backend container every 30 seconds) queries:
  ```sql
  SELECT * FROM assessment_jobs 
  WHERE status IN ('RUNNING', 'CLAIMED') 
    AND last_heartbeat_at < NOW() - INTERVAL '60 seconds';
  ```
  For matching jobs:
  1. Sets `status = 'FAILED'`, `error_message = 'Job timed out: runner heartbeat lost (worker crash or network partition)'`.
  2. Sets corresponding `Assessment.status = 'FAILED'`.
  3. Updates current active `assessment_steps` to `state = 'failed'`, `message = 'Runner heartbeat lost'`.
  4. Records `ASSESSMENT_EXECUTION_STALE_TIMEOUT` in `audit_logs`.

### 5.3 Step State Protocol
Every stage update writes to `assessment_steps`:
| Field | Type | Description |
|---|---|---|
| `assessment_id` | UUID | Foreign key referencing `assessments.id` |
| `key` | String(64) | Canonical key: `validate_target_and_scope`, `collect_domain_dns`, etc. |
| `label` | String(128) | Human-readable stage title for the UI stepper |
| `state` | String(32) | `pending`, `in_progress`, `completed`, `failed`, `skipped` |
| `message` | Text | Real-time status update displayed in UI step card |
| `started_at` | DateTime | Timestamp when the stage began execution |
| `completed_at` | DateTime | Timestamp when stage finished |
| `duration_seconds` | Integer | Wall-clock elapsed duration |
| `order_index` | Integer | Stepper sequence (1 to 5) |

---

## 6. Safety Controls, Ownership Verification & Quotas

### 6.1 Domain Ownership Verification (Pre-Flight Barrier)
To ensure ReconShield is never used to inspect unauthorized public third-party web assets without consent:
- **Lab Bypass:** Private lab scopes (`settings.ALLOWED_LAB_SCOPES`, e.g., `*.reconshield.internal`, `10.0.0.0/8`, `192.168.0.0/16`) are marked pre-authorized for development and capstone defense.
- **Public Target Requirement:** For public internet FQDNs, an ownership token must be verified before Stage 2 can begin.
  - **Verification Method A (DNS TXT):** Record `_reconshield-challenge.<domain>` containing token `reconshield-verification=<token>`.
  - **Verification Method B (HTTP Well-Known):** File hosted at `https://<domain>/.well-known/reconshield-verification.txt` containing the token.
  - If neither record matches, the assessment is halted with status `FAILED` and error code `OWNERSHIP_UNVERIFIED`.

### 6.2 Emergency Kill Switch
- The backend exposes `POST /api/v1/assessments/{id}/cancel` (restricted to Assessor and Admin).
- When triggered:
  1. Sets `assessment_jobs.status = 'CANCELLING'`.
  2. Signals the runner's `asyncio.Event` cancellation token.
  3. The `AuditedHttpClient` aborts open TCP sockets immediately with `ConnectionAbortedError`.
  4. The engine records partial findings obtained before cancellation, marks active step as `skipped`, and transitions status to `CANCELLED`.

### 6.3 Concurrency & Resource Caps
- **Max Concurrent Jobs per User:** 2 active assessments.
- **Global Concurrency Cap:** 5 concurrent engine jobs across the entire instance (configurable via `ENGINE_MAX_CONCURRENT_JOBS`).
- **Target Rate Limit:** Hard limit of 5 requests per second per target domain with a token-bucket burst limit of 10.
- **Total Scan Duration Cap:** Hard timeout of 300 seconds (5 minutes) per assessment job. Any job exceeding 5 minutes is gracefully finalized.

---

## 7. Security Check Catalog by Profile

All checks are strictly non-intrusive, read-only observations.

### 7.1 `BASIC` Profile Checks (Safe for Any Environment)

| Check ID | Check Name | What It Observes | Why It Is Non-Intrusive |
|---|---|---|---|
| `chk_tls_version_negotiation` | TLS Protocol Version Audit | Supported TLS protocol versions (rejects SSLv2, SSLv3, TLS 1.0, TLS 1.1; verifies TLS 1.2 and TLS 1.3). | Performs standard TLS ClientHello handshake; sends zero exploit payloads. |
| `chk_tls_certificate_validity` | TLS Certificate Inspection | Certificate validity period, CN/SAN matches target hostname, trusted CA chain, revocation status (OCSP/CRL), not self-signed. | Parses public X.509 certificate presented during standard handshake. |
| `chk_http_strict_transport` | HSTS Header Validation | Inspects `Strict-Transport-Security` header: presence, `max-age` $\ge 31536000$, `includeSubDomains`, `preload`. | Reads passive HTTP response headers from a single standard `GET /` request. |
| `chk_content_security_policy` | Content Security Policy Audit | Inspects `Content-Security-Policy`: presence, absence of `unsafe-inline` / `unsafe-eval`, presence of `default-src` / `frame-ancestors`. | Inspects passive HTTP response headers; no scripts or frames injected. |
| `chk_clickjacking_defense` | Clickjacking Framing Protection | Presence of `X-Frame-Options` (`DENY` or `SAMEORIGIN`) and CSP `frame-ancestors`. | Reads passive response headers. |
| `chk_cookie_security_flags` | Session Cookie Flags Audit | Inspects all `Set-Cookie` directives: presence of `Secure`, `HttpOnly`, and valid `SameSite` (`Lax` or `Strict`). | Reads passive headers; cookies are redacted and never reused. |
| `chk_mime_sniffing_protection` | MIME-Sniffing Defense | Presence of `X-Content-Type-Options: nosniff`. | Reads passive response headers. |
| `chk_referrer_policy` | Referrer Policy Configuration | Presence of `Referrer-Policy` (ensuring `strict-origin-when-cross-origin` or stricter). | Reads passive response headers. |
| `chk_permissions_policy` | Permissions Policy Header | Presence of modern `Permissions-Policy` disabling unused browser APIs (camera, microphone, geolocation). | Reads passive response headers. |
| `chk_cors_misconfiguration` | CORS Header Inspection | Sends standard pre-flight/origin requests with null and arbitary origins to observe `Access-Control-Allow-Origin` and `Access-Control-Allow-Credentials`. | Tests header reflection; never accesses unauthorized cross-origin data. |
| `chk_dns_security_spf_dmarc` | DNS Email Security Hygiene | Queries DNS TXT records for SPF (`v=spf1`) and DMARC (`v=DMARC1`) records to identify spoofing risks. | Standard public DNS queries only; no emails are dispatched. |

### 7.2 `EXTENDED_LAB` Profile Checks (Deep Inspection for Labs & Verified Targets)

| Check ID | Check Name | What It Observes | Why It Is Non-Intrusive |
|---|---|---|---|
| `chk_tls_cipher_suite_audit` | TLS Cipher Suite Enumeration | Enumerates accepted cipher suites; flags deprecated ciphers (RC4, 3DES, CBC-mode ciphers with known padding weaknesses, null ciphers, export ciphers). | Uses standard TLS ClientHello cipher lists without triggering exploits. |
| `chk_server_banner_disclosure` | Server Banner & Version Leakage | Inspects `Server`, `X-Powered-By`, and `X-AspNet-Version` headers for granular version disclosure (e.g. `Apache/2.4.49`). Correlates with local `cve_cache`. | Passive inspection of metadata returned by server. |
| `chk_http_method_tampering` | Permitted HTTP Methods | Sends standard `OPTIONS` request to inspect `Allow` / `Access-Control-Allow-Methods` header (flags dangerous methods like `TRACE` or `PUT`). | Single `OPTIONS` request; does not invoke `PUT` or delete data. |
| `chk_well_known_hygiene` | Security Hygiene Metadata | Performs single GET requests for standard public metadata: `/robots.txt`, `/.well-known/security.txt`, and `/sitemap.xml`. Checks for sensitive path leakage. | Requests files specifically intended for public search engines and security researchers. |
| `chk_http_downgrade_redirect` | Plaintext HTTP Redirection | Verifies that port 80 strictly issues a `301 Moved Permanently` redirecting to `https://`. Flags plaintext content served on port 80. | Single standard HTTP request; tests protocol upgrade compliance. |

---

## 8. Required Database Schema Changes

To support the security assessment engine without modifying existing table contracts, four new tables and targeted column additions are required.

```mermaid
erDiagram
    assessments ||--o{ assessment_steps : "tracks progress in"
    assessments ||--o{ check_results : "produces"
    assessments ||--o{ assessment_jobs : "queued via"
    assessment_scopes ||--o{ ownership_verifications : "verified by"
    findings ||--o{ vulnerability_references : "linked to"
    cve_cache ||--o{ vulnerability_references : "populates"

    assessment_steps {
        uuid id PK
        uuid assessment_id FK
        string key
        string label
        string state
        text message
        datetime started_at
        datetime completed_at
        int duration_seconds
        int order_index
    }

    check_results {
        uuid id PK
        uuid assessment_id FK
        string check_id
        string check_title
        string status
        int duration_ms
        jsonb observations
        jsonb raw_evidence
        text error_message
    }

    ownership_verifications {
        uuid id PK
        uuid scope_id FK
        string domain
        string method
        string token
        string status
        datetime verified_at
        datetime expires_at
    }

    cve_cache {
        string cve_id PK
        string vendor
        string product
        string version_range
        float cvss_v3_score
        string severity
        text description
        jsonb references
        datetime published_at
    }
```

### 8.1 Schema Details

#### 1. `assessment_steps` Table
Stores persisted step progress for real-time frontend synchronization:
```sql
CREATE TABLE assessment_steps (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    assessment_id UUID NOT NULL REFERENCES assessments(id) ON DELETE CASCADE,
    key VARCHAR(64) NOT NULL,
    label VARCHAR(128) NOT NULL,
    state VARCHAR(32) NOT NULL DEFAULT 'pending',
    message TEXT,
    started_at TIMESTAMPTZ,
    completed_at TIMESTAMPTZ,
    duration_seconds INT,
    order_index INT NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_step_state CHECK (state IN ('pending', 'in_progress', 'completed', 'failed', 'skipped')),
    CONSTRAINT uq_assessment_step_key UNIQUE (assessment_id, key)
);
CREATE INDEX ix_assessment_steps_assessment_id ON assessment_steps(assessment_id);
```

#### 2. `check_results` Table
Stores individual check plugin execution records and evidence:
```sql
CREATE TABLE check_results (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    assessment_id UUID NOT NULL REFERENCES assessments(id) ON DELETE CASCADE,
    check_id VARCHAR(64) NOT NULL,
    check_title VARCHAR(128) NOT NULL,
    status VARCHAR(32) NOT NULL,
    duration_ms INT NOT NULL,
    observations JSONB NOT NULL DEFAULT '[]'::jsonb,
    raw_evidence JSONB NOT NULL DEFAULT '{}'::jsonb,
    error_message TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_check_result_status CHECK (status IN ('SUCCESS', 'FAILED', 'SKIPPED'))
);
CREATE INDEX ix_check_results_assessment_id ON check_results(assessment_id);
```

#### 3. `ownership_verifications` Table
Tracks domain ownership challenge tokens:
```sql
CREATE TABLE ownership_verifications (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    scope_id UUID REFERENCES assessment_scopes(id) ON DELETE CASCADE,
    domain VARCHAR(255) NOT NULL,
    verification_method VARCHAR(32) NOT NULL,
    token VARCHAR(128) NOT NULL,
    status VARCHAR(32) NOT NULL DEFAULT 'PENDING',
    verified_at TIMESTAMPTZ,
    expires_at TIMESTAMPTZ NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_verification_status CHECK (status IN ('PENDING', 'VERIFIED', 'FAILED', 'EXPIRED')),
    CONSTRAINT chk_verification_method CHECK (verification_method IN ('DNS_TXT', 'HTTP_WELL_KNOWN'))
);
CREATE INDEX ix_ownership_domain ON ownership_verifications(domain);
```

#### 4. `cve_cache` Table
Local offline repository of matched CVE records (seeded with standard web perimeter signatures):
```sql
CREATE TABLE cve_cache (
    cve_id VARCHAR(32) PRIMARY KEY,
    vendor VARCHAR(64) NOT NULL,
    product VARCHAR(64) NOT NULL,
    version_affected_spec VARCHAR(255) NOT NULL,
    cvss_v3_score FLOAT,
    severity VARCHAR(16) NOT NULL,
    summary TEXT NOT NULL,
    reference_urls JSONB NOT NULL DEFAULT '[]'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX ix_cve_product_vendor ON cve_cache(product, vendor);
```

#### 5. `assessment_jobs` Heartbeat Addition
Adds heartbeat tracking column:
```sql
ALTER TABLE assessment_jobs ADD COLUMN IF NOT EXISTS last_heartbeat_at TIMESTAMPTZ;
```

---

## 9. Next Steps & Approval Gate

This technical specification is submitted for review and approval before implementation.

### Implementation Roadmap (Post-Approval)
1. **Database Migration (`alembic`):** Create Alembic migration for `assessment_steps`, `check_results`, `ownership_verifications`, `cve_cache`, and `assessment_jobs.last_heartbeat_at`.
2. **Audited Network Client (`AuditedHttpClient`):** Implement pinned-IP transport, redirect re-validator, response size cap, and secret redactor.
3. **Check Plugin Registry & Core Checks:** Implement `SecurityCheckPlugin` interface, registry, and the 16 non-intrusive check plugins.
4. **Concrete Assessment Engine Implementation:** Replace `NotConfiguredEngine` with `LocalSandboxAssessmentEngine` implementing the 5-stage pipeline.
5. **Unit & Integration Test Suite:** Build comprehensive tests verifying non-intrusiveness, timeout handling, secret redaction, SSRF blocking, and stage persistence.
