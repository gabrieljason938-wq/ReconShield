# ReconShield Assessment Engine: System Architecture & Design

## 1. System Topology & Architectural Overview

ReconShield is structured around a decoupled, three-tier service architecture optimized for security, auditability, and worker sandboxing:

```mermaid
flowchart TD
    subgraph ClientLayer["Presentation Tier"]
        UI["React 18 + Vite Frontend Client"]
    end

    subgraph ApiLayer["Application Tier (FastAPI)"]
        Router["API Gateway / v1 Routers"]
        AuthMiddleware["JWT Authentication & RBAC"]
        RateLimiter["Token-Bucket Rate Limiter"]
        TargetSvc["Target & Scope Validator"]
        AuditSvc["Audit Logging Service"]
        ReportSvc["Report Generation Engine"]
    end

    subgraph DataLayer["Storage Tier"]
        DB[("PostgreSQL 16 / SQLite Engine")]
        AuditStore[("Immutable Audit Trail")]
        CVEDB[("Offline CVE Intelligence Database")]
    end

    subgraph EngineLayer["Assessment Worker Sandbox (Isolated Egress)"]
        Worker["AssessmentWorker Daemon"]
        Pipeline["5-Stage PipelineRunner"]
        Gateway["AuditedNetworkClient Gateway"]
        SSRF["Zero-Trust SSRF & DNS Pinning"]
    end

    UI -->|"HTTPS / REST API"| Router
    Router --> AuthMiddleware
    AuthMiddleware --> RateLimiter
    RateLimiter --> TargetSvc
    TargetSvc --> DB
    AuditSvc --> AuditStore
    ReportSvc --> DB

    Worker -->|"Poll Claims (FOR UPDATE SKIP LOCKED)"| DB
    Worker --> Pipeline
    Pipeline --> Gateway
    Gateway --> SSRF
    Pipeline --> CVEDB
    SSRF -->|"Pinned Outbound TCP/TLS"| ExternalTarget["Target Perimeter Infrastructure"]
```

---

## 2. Five-Stage Pipeline Execution Flow

The assessment engine executes 5 strictly staged phases. Each step transitions through persisted states (`pending` -> `in_progress` -> `completed` / `failed` / `skipped`) with honest milestone telemetry:

```mermaid
sequenceDiagram
    autonumber
    participant W as AssessmentWorker
    participant P as PipelineRunner
    participant DB as Relational Database
    participant Net as AuditedNetworkClient
    participant Ext as Target Perimeter

    W->>DB: Claim QUEUED Job (Atomic Transition to RUNNING)
    W->>P: Execute Pipeline(job_id)

    rect rgb(240, 248, 255)
    Note over P,Ext: Stage 1: Target Scope & Ownership Verification
    P->>DB: Load Target & Scope Attestation
    P->>Net: Verify Ownership Challenge (DNS TXT / HTTP Well-Known)
    alt Target Verified
        P->>DB: Mark Target Status = VERIFIED; Step 1 = Completed
    else Target Unverified
        P->>DB: Mark Target requires_authorization; Halt Assessment
    end
    end

    rect rgb(245, 245, 245)
    Note over P,Ext: Stage 2: DNS Enumeration & Infrastructure Mapping
    P->>Net: Collect RFC DNS Records (A, AAAA, MX, TXT, NS, SOA, CAA)
    P->>DB: Ingest Discovered Assets & Infrastructure Details; Step 2 = Completed
    end

    rect rgb(240, 255, 240)
    Note over P,Ext: Stage 3: Extended Service & Web Configuration Discovery
    P->>Net: Audited TCP Probe Safe Ports (Banner Collection)
    P->>Net: Audited HTTP Checks (TLS, Headers, Cookies, CORS, Standard Files)
    P->>DB: Ingest Discovered Services & Web Findings; Step 3 = Completed
    end

    rect rgb(255, 250, 240)
    Note over P,Ext: Stage 4: Vulnerability Intelligence & CVE Correlation
    P->>P: Extract Signatures (Server, X-Powered-By, meta tags)
    P->>P: Correlate against Local CVE Database with SemVer Range Checking
    P->>DB: Ingest CVE Findings with Backporting Notices; Step 4 = Completed
    end

    rect rgb(255, 240, 245)
    Note over P,Ext: Stage 5: Executive Risk Scoring & Report Compilation
    P->>P: Compute Deterministic Posture Score & Letter Grade
    P->>DB: Generate Report Record (PDF, CSV, JSON Available); Step 5 = Completed
    end

    P->>DB: Mark Assessment COMPLETED; Finished Timestamp Set
    P->>DB: Write Immutable Audit Log (ASSESSMENT_COMPLETED)
```

---

## 3. Audited Network Gateway & SSRF Defense

All outbound connections from the engine are strictly encapsulated within `AuditedNetworkClient` (`backend/app/engine/net.py`). Modules within `backend/app/engine/` are prohibited from importing network libraries directly:

```mermaid
stateDiagram-v2
    [*] --> ParseTarget: Raw Target URL
    ParseTarget --> CheckScheme: Validate Scheme (http / https)
    CheckScheme --> CheckPort: Validate Port (80, 443, 8080, 8443)
    CheckPort --> ResolveDNS: DNS Resolution (socket.getaddrinfo)
    ResolveDNS --> ValidateIP: Check Resolved IP Against SSRF Rules

    state ValidateIP {
        [*] --> CheckLoopback: Is 127.0.0.0/8 or ::1?
        CheckLoopback --> CheckPrivate: Is RFC 1918 (10/8, 172.16/12, 192.168/16)?
        CheckPrivate --> CheckCloudMeta: Is Cloud Metadata (169.254.169.254, etc.)?
        CheckCloudMeta --> CheckLinkLocal: Is Link-Local or Multicast?
        CheckLinkLocal --> IPValid: All Checks Passed (Public Routable IP)
    }

    ValidateIP --> SSRFAbort: IP Blocked
    ValidateIP --> PinIP: Pin Address

    state PinIP {
        [*] --> BindSocket: Bind Transport Direct to IP
        BindSocket --> SetHostHeader: Set Host: <normalized_hostname>
        SetHostHeader --> SetSNI: Set TLS SNI: <normalized_hostname>
    }

    PinIP --> RateLimiter: Token-Bucket Check
    RateLimiter --> StreamResponse: Execute GET / HEAD
    StreamResponse --> GuardBomb: Stream Chunks <= 10MB
    GuardBomb --> SanitizeSecrets: Scrub Credentials / Tokens
    SanitizeSecrets --> RecordAuditLog: Log Request Duration & Status
    RecordAuditLog --> [*]: Return AuditedResponse
```

---

## 4. Relational Database Schema & Data Models

ReconShield employs SQLAlchemy with PostgreSQL (production) and SQLite (offline tests):

```mermaid
erDiagram
    USERS ||--o{ ASSESSMENTS : creates
    USERS ||--o{ AUDIT_LOGS : triggers
    ASSESSMENTS ||--o{ ASSESSMENT_TARGETS : includes
    ASSESSMENTS ||--o{ ASSESSMENT_STEPS : progresses
    ASSESSMENTS ||--o{ ASSESSMENT_JOBS : executes
    ASSESSMENTS ||--o{ ASSETS : discovers
    ASSESSMENTS ||--o{ FINDINGS : identifies
    ASSESSMENTS ||--o{ REPORTS : compiles
    ASSETS ||--o{ SERVICES : hosts
    SERVICES ||--o{ FINDINGS : associates

    ASSESSMENTS {
        uuid id PK
        string name
        string target_url
        string assessment_type
        string status
        boolean authorization_confirmed
        datetime started_at
        datetime completed_at
        int progress
        int findings_count
        string highest_severity
        int posture_score
        string posture_grade
    }

    ASSESSMENT_TARGETS {
        uuid id PK
        uuid assessment_id FK
        string url
        string hostname
        int port
        string verification_status
        string verification_token
        string verification_method
        datetime verified_at
    }

    ASSESSMENT_STEPS {
        uuid id PK
        uuid assessment_id FK
        string step_key
        string label
        string state
        int order_index
        string message
        datetime started_at
        datetime finished_at
    }

    FINDINGS {
        uuid id PK
        uuid assessment_id FK
        string title
        string severity
        string category
        string description
        string remediation
        string cve_id
        float cvss_score
        string confidence
        json evidence
    }

    AUDIT_LOGS {
        uuid id PK
        uuid user_id FK
        string action
        string entity_type
        string entity_id
        json metadata
        string ip_address
        datetime created_at
    }
```

---

## 5. Worker Isolation & Container Sandbox Posture

In containerized environments (`docker-compose.yml`), the worker process runs under defense-in-depth isolation constraints:
- **Non-Root User**: Runs as `1000:1000` (`reconshield`).
- **Read-Only Root Filesystem**: Root filesystem is mounted read-only (`read_only: true`).
- **Ephemeral Scratch Mounts**: Only `/tmp` and `/app/logs` are writable via in-memory `tmpfs` mounts with `noexec,nosuid,size=64m`.
- **Capability Dropping**: All Linux kernel capabilities are dropped (`cap_drop: [ALL]`).
- **Strict Resource Ceilings**: Constrained to 1.0 CPU cores and 512MB RAM (`deploy.resources.limits`).
- **Dedicated Egress Network**: Isolated within `reconshield-worker-egress` bridge, preventing direct access to administrative database containers or other internal host processes.
