# ReconShield — Backend Foundation Implementation Plan

> **Document Version**: 1.0.0  
> **Target Milestone**: Backend Foundation (Backend Core, Database, Auth, REST APIs, Security Controls, Audit Logging, Frontend Integration)  
> **Status**: Ready for User Review & Approval  
> **Author**: Senior Python Backend Engineer / PostgreSQL Engineer / Application Security Engineer  

---

## 1. Executive Summary & Project Context

**ReconShield** is an ethical hacking, penetration testing telemetry, and continuous attack surface management platform developed as a final-year cybersecurity capstone. The platform enables security professionals and authorized organizations to perform controlled, authorized security posture assessments of web applications and network assets.

### 1.1 Scope of the Current Milestone
This milestone is strictly confined to the **Backend Foundation**:
- Enterprise-grade, layered FastAPI backend service adhering to clean architecture.
- PostgreSQL database persistence via SQLAlchemy 2.x with async engines and Alembic migrations.
- Zero-trust authentication and server-side authorization (Argon2id, PyJWT, RBAC, scope verification).
- High-integrity RESTful API contract mirroring `API_CONTRACT.md` and `openapi.yaml`.
- Immutable security audit logging on all mutations and security-sensitive events.
- Defensive application security controls (RFC security headers, CWE-1236 CSV formula injection defense, ReportLab executive PDF generation, correlation ID tracing, unhandled exception shielding).
- Full compatibility with the existing React frontend without redesigning UI components.

*Note: The actual active security scanner / probe execution engine (e.g. live network sockets, port fuzzers, exploit payloads) is reserved for a future milestone. In this milestone, all assessment lifecycle states, assets, findings, and reports are fully modeled, validated, and persisted in PostgreSQL through real database transactions.*

---

## 2. Existing Frontend Architecture & Repository Inspection

### 2.1 Technology Stack & Versions
- **Frontend Framework**: React 19.2.8 (`react`, `react-dom`)
- **Build Tool**: Vite 8.3.0 (`@vitejs/plugin-react` 6.1.1)
- **Language**: TypeScript ~6.0.2 with strict type-checking
- **Styling**: Tailwind CSS v4.3.3 (`@tailwindcss/vite`, `clsx`, `tailwind-merge`) with custom design tokens defined in `src/styles/tokens.css`
- **State Management & Data Fetching**: TanStack React Query v5.104.3 (`@tanstack/react-query`, `@tanstack/react-query-devtools`)
- **Client-Side Routing**: React Router DOM v7.18.4 (`react-router-dom`)
- **Form Handling & Validation**: React Hook Form 7.90.0 with `@hookform/resolvers` 5.9.2 and Zod 4.6.7
- **Iconography**: Lucide React 1.58.0
- **Testing Frameworks**: Vitest 5.0.5, Happy DOM 21.0.3, `@testing-library/react` 16.3.3, `@testing-library/jest-dom` 7.0.1, `axe-core` 4.14.0, `vitest-axe` 0.1.0, Playwright 1.64.1
- **Package Manager & Runtimes**: Node.js v22.2.0, npm 10.7.0 (using `package-lock.json`)

### 2.2 Component Hierarchy & Layout Structure
The frontend architecture follows modular, domain-driven organization:
```
src/
├── api/                   # Central API service facade, HTTP client, schemas, mock engine
├── components/
│   ├── layout/            # AppLayout (Header, Sidebar, Navigation)
│   └── ui/                # 32 atomic UI components adhering to Google Stitch design tokens:
│                          # Badge, SeverityBadge, StatusBadge, VerificationBadge,
│                          # Button, Card, Checkbox, DataTable, Dialog, BottomSheet,
│                          # MetricCard, Pagination, PasswordField, ProgressBar,
│                          # RadioCard, SearchField, Select, Stepper, Tabs, TextField,
│                          # Toast, Tooltip, UrlField, CodeBlock, FilterChip, Skeleton,
│                          # ErrorBoundary, EmptyState, ErrorState, InlineError
├── context/               # Global contexts (ToastContext)
├── features/              # Feature modules (assessments, assets, auth, dashboard, reports, vulnerabilities)
├── lib/                   # Utility libraries (csv.ts with formula injection defense)
├── pages/                 # Route-level page components (16 pages + tests)
├── styles/                # Design tokens and theme variables (tokens.css)
└── types/                 # Shared domain types and schema interfaces
```

### 2.3 Routing & Navigation Model
Configured in `src/App.tsx`:
| Route | Component | Access Control | Description |
| :--- | :--- | :--- | :--- |
| `/login` | `LoginPage` | Public | Assessor email/password credentials exchange |
| `/dev/tokens` | `TokensDevPage` | Public (Dev) | Design system token visualizer |
| `/dev/components`| `ComponentsDevPage` | Public (Dev) | UI component library catalog |
| `/` | `Dashboard` | Authenticated (`ProtectedRoute`) | Security posture score, active scans, metrics |
| `/assessments` | `AssessmentsPage` | Authenticated (`ProtectedRoute`) | Assessment registry table, filters, pagination |
| `/assessments/new` | `NewAssessmentPage` | Authenticated (`ProtectedRoute`) | Assessment creation wizard & scope attestation |
| `/assessments/:id` | `AssessmentProgressPage` | Authenticated (`ProtectedRoute`) | Real-time scan telemetry & 5-stage pipeline stepper |
| `/assets` | `AssetsPage` | Authenticated (`ProtectedRoute`) | Attack surface inventory, scope filter |
| `/vulnerabilities`| `VulnerabilitiesPage` | Authenticated (`ProtectedRoute`) | Findings table, severity triage, multi-factor filter |
| `/vulnerabilities/:id` | `VulnerabilityDetailPage`| Authenticated (`ProtectedRoute`) | Deep finding analysis, CVSS details, remediation |
| `/reports` | `ReportsPage` | Authenticated (`ProtectedRoute`) | Security reports list, filters |
| `/reports/:id` | `ReportDetailPage` | Authenticated (`ProtectedRoute`) | Executive summary, PDF & CSV export actions |
| `/notifications` | `NotificationsPage` | Authenticated (`ProtectedRoute`) | Security event stream, read/unread status |
| `/settings` | `SettingsPage` | Authenticated (`ProtectedRoute`) | Assessor preferences, defaults, scan profiles |
| `/help` | `HelpPage` | Authenticated (`ProtectedRoute`) | Platform documentation, contact, methodology |

### 2.4 Existing API Service Layer (`src/api`)
The data layer is abstracted through a unified facade:
- **`src/api/index.ts`**: The single public entry point for all frontend components. Exports the active `api` client (switching between `realClient` and `mockClient`) based on `VITE_USE_MOCK` and `VITE_API_BASE_URL`.
- **`src/api/client.ts`**: Production fetch client implementing:
  - Base URL configuration via `import.meta.env.VITE_API_BASE_URL`.
  - Bearer token retrieval from `sessionStorage` (`rs_token`).
  - Automatic `x-request-id` header capture and propagation.
  - Runtime validation with Zod schemas (`src/api/schemas.ts`).
  - RFC error handling via typed `ApiError` (`UNAUTHORIZED`, `FORBIDDEN`, `NOT_FOUND`, `CONFLICT`, `VALIDATION_ERROR`, `RATE_LIMITED`, `INTERNAL_SERVER_ERROR`).
  - Global `auth:unauthorized` dispatch on 401 status to redirect users to `/login`.
- **`src/api/mock/engine.ts` & `src/api/mock/data.ts`**: Stateful in-memory mock engine with simulated network latency (120ms–450ms) and live assessment progression simulation.

### 2.5 Current Environment Configuration
- **Root `.env.example`**:
  ```env
  VITE_API_BASE_URL=http://localhost:8080/api/v1
  VITE_USE_MOCK=true
  ```
- **Backend Configuration (`backend/.env.example`)**:
  - `PORT=8000` (FastAPI service)
  - `SECRET_KEY`: Minimum 32-character JWT secret
  - `DATABASE_URL`: `postgresql+psycopg://reconshield:reconshield@localhost:5432/reconshield` (with SQLite fallback)
  - `BACKEND_CORS_ORIGINS`: JSON array of allowed frontend origins

---

## 3. Frontend Page to Backend API Endpoint Mapping

The following table comprehensively maps every page in the ReconShield application to the required backend REST endpoints:

| Frontend Page | Triggering Action / Component | HTTP Method | Endpoint Path | Payload / Query Parameters | Response Schema | Expected Error Codes | Required Role |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **LoginPage** (`/login`) | Submit login form | `POST` | `/api/v1/auth/login` | `{ email, password }` | `ApiEnvelope<{ user: User, token: string }>` | `401 Unauthorized`<br>`422 Validation` | Public |
| **AppLayout / Header** | On load / refresh | `GET` | `/api/v1/auth/me` | None (Bearer header) | `ApiEnvelope<User>` | `401 Unauthorized` | Any authenticated |
| **AppLayout / Header** | Logout button | `POST` | `/api/v1/auth/logout` | None (Bearer header) | `{ success: boolean }` | `401 Unauthorized` | Any authenticated |
| **Dashboard** (`/`) | Page mount | `GET` | `/api/v1/dashboard/stats` | None | `ApiEnvelope<DashboardStats>` | `401 Unauthorized` | Viewer / Assessor / Admin |
| **Dashboard** (`/`) | Recent scans list | `GET` | `/api/v1/assessments` | `page=1&pageSize=5&sortBy=startedAt&sortDir=desc` | `PaginatedEnvelope<Assessment>` | `401 Unauthorized` | Viewer / Assessor / Admin |
| **AssessmentsPage** (`/assessments`) | Table load & pagination | `GET` | `/api/v1/assessments` | `page`, `pageSize`, `status`, `search`, `sortBy`, `sortDir` | `PaginatedEnvelope<Assessment>` | `401 Unauthorized` | Viewer / Assessor / Admin |
| **NewAssessmentPage** (`/assessments/new`) | Form submission | `POST` | `/api/v1/assessments` | `{ targetUrl, profile, authorized, notes, enableSSLCheck, enablePortScan, enableHeaderAnalysis }` | `ApiEnvelope<Assessment>` | `401 Unauthorized`<br>`403 Forbidden` (out of scope or unconfirmed)<br>`409 Conflict`<br>`422 Validation` | Assessor / Admin |
| **AssessmentProgressPage** (`/assessments/:id`) | Polling / Live details | `GET` | `/api/v1/assessments/{id}` | Path param `id` | `ApiEnvelope<Assessment>` | `401 Unauthorized`<br>`404 Not Found` | Viewer / Assessor / Admin |
| **AssessmentProgressPage** (`/assessments/:id`) | Cancel scan button | `POST` | `/api/v1/assessments/{id}/cancel` | Path param `id` | `ApiEnvelope<Assessment>` | `401 Unauthorized`<br>`403 Forbidden`<br>`409 Conflict` (already finished) | Assessor / Admin |
| **AssetsPage** (`/assets`) | Table load & filters | `GET` | `/api/v1/assets` | `page`, `pageSize`, `type`, `scope`, `status`, `search`, `sortBy`, `sortDir` | `PaginatedEnvelope<Asset>` | `401 Unauthorized` | Viewer / Assessor / Admin |
| **AssetsPage** (`/assets`) | Row detail modal | `GET` | `/api/v1/assets/{id}` | Path param `id` | `ApiEnvelope<Asset>` | `401 Unauthorized`<br>`404 Not Found` | Viewer / Assessor / Admin |
| **VulnerabilitiesPage** (`/vulnerabilities`) | Table load & filters | `GET` | `/api/v1/findings` | `page`, `pageSize`, `severity`, `status`, `verification`, `search`, `assessmentId`, `sortBy`, `sortDir` | `PaginatedEnvelope<Finding>` | `401 Unauthorized` | Viewer / Assessor / Admin |
| **VulnerabilityDetailPage** (`/vulnerabilities/:id`) | Page mount | `GET` | `/api/v1/findings/{id}` | Path param `id` | `ApiEnvelope<Finding>` | `401 Unauthorized`<br>`404 Not Found` | Viewer / Assessor / Admin |
| **VulnerabilityDetailPage** (`/vulnerabilities/:id`) | Triage status update | `PATCH` | `/api/v1/findings/{id}/status` | `{ status, notes }` | `ApiEnvelope<Finding>` | `401 Unauthorized`<br>`403 Forbidden` (Viewer role)<br>`404 Not Found`<br>`422 Validation` | Assessor / Admin |
| **ReportsPage** (`/reports`) | Table load | `GET` | `/api/v1/reports` | None | `ApiEnvelope<Report[]>` | `401 Unauthorized` | Viewer / Assessor / Admin |
| **ReportDetailPage** (`/reports/:id`) | Report metadata | `GET` | `/api/v1/reports/{assessmentId}`| Path param `assessmentId` | `ApiEnvelope<Report>` | `401 Unauthorized`<br>`404 Not Found` | Viewer / Assessor / Admin |
| **ReportDetailPage** (`/reports/:id`) | Export CSV button | `GET` | `/api/v1/reports/{assessmentId}/export?format=csv` | Path param `assessmentId`, query `format=csv` | `text/csv` stream (Safe formula injection encoded) | `401 Unauthorized`<br>`404 Not Found` | Viewer / Assessor / Admin |
| **ReportDetailPage** (`/reports/:id`) | Export PDF button | `GET` | `/api/v1/reports/{assessmentId}/export?format=pdf` | Path param `assessmentId`, query `format=pdf` | `application/pdf` binary stream | `401 Unauthorized`<br>`404 Not Found` | Viewer / Assessor / Admin |
| **NotificationsPage** (`/notifications`) | List notifications | `GET` | `/api/v1/notifications` | `page`, `pageSize` | `PaginatedEnvelope<Notification>` | `401 Unauthorized` | Any authenticated |
| **NotificationsPage** (`/notifications`) | Mark single read | `POST` | `/api/v1/notifications/{id}/read`| Path param `id` | `200 OK` | `401 Unauthorized`<br>`404 Not Found` | Any authenticated |
| **NotificationsPage** (`/notifications`) | Mark all read | `POST` | `/api/v1/notifications/read-all` | None | `200 OK` | `401 Unauthorized` | Any authenticated |
| **SettingsPage** (`/settings`) | Fetch preferences | `GET` | `/api/v1/settings` | None | `ApiEnvelope<Settings>` | `401 Unauthorized` | Any authenticated |
| **SettingsPage** (`/settings`) | Save preferences | `PATCH` | `/api/v1/settings` | `{ notificationsEmail, notificationsBrowser, alertOnCritical, alertOnHigh, defaultScanProfile, reportFormat, timezone }` | `ApiEnvelope<Settings>` | `401 Unauthorized`<br>`422 Validation` | Assessor / Admin |

---

## 4. Required Database Entities & Relational Schema

All entities are implemented with SQLAlchemy 2.0 declarative models, using explicit column constraints, foreign key referential integrity, and performant indexes.

```mermaid
erDiagram
    User ||--o{ UserSettings : "has"
    User ||--o{ Notification : "receives"
    User ||--o{ AuditLog : "initiates"
    User ||--o{ Assessment : "launches"
    
    AuthorizedScope ||--o{ Assessment : "authorizes"
    
    Assessment ||--|{ AssessmentStep : "progresses through"
    Assessment ||--o{ Finding : "uncovers"
    Assessment ||--o{ Report : "generates"
    
    Asset ||--o{ Finding : "associated with"
    
    User {
        string id PK
        string email UK
        string hashed_password
        string name
        string role
        string avatar_initials
        string organization_name
        boolean is_active
        timestamp created_at
        timestamp last_login_at
    }

    AuthorizedScope {
        string id PK
        string domain UK
        string owner
        string verification_status
        string scope_token
        timestamp added_at
    }

    Assessment {
        string id PK
        string report_id UK
        string target_url
        string profile
        string status
        integer progress
        string highest_severity
        integer findings_count
        integer critical_count
        integer high_count
        integer medium_count
        integer low_count
        integer informational_count
        integer assets_discovered
        string initiated_by
        text notes
        text error_message
        timestamp started_at
        timestamp finished_at
    }

    AssessmentStep {
        string id PK
        string assessment_id FK
        string key
        string label
        string state
        string message
        integer duration_seconds
        integer order_index
        timestamp started_at
        timestamp completed_at
    }

    Asset {
        string id PK
        string hostname
        string ip
        string type
        string service
        string version
        integer findings_count
        string status
        string scope
        json ports
        json technologies
        integer risk_score
        string asn
        string reverse_dns
        string scope_token
        timestamp last_assessed_at
    }

    Finding {
        string id PK
        string assessment_id FK
        string asset_id FK
        string title
        string severity
        string status
        string verification
        string endpoint
        text evidence
        text impact
        string detection_method
        string cve
        float cvss
        json remediation
        text notes
        json references
        json tags
        timestamp detected_at
        timestamp updated_at
    }

    Report {
        string id PK
        string assessment_id FK
        string report_id UK
        string generated_by
        text summary
        integer findings_count
        integer critical_count
        integer high_count
        integer medium_count
        integer low_count
        integer informational_count
        string target_url
        string profile
        json formats
        string download_url
        timestamp generated_at
    }

    UserSettings {
        string id PK
        string user_id FK,UK
        boolean notifications_email
        boolean notifications_browser
        boolean alert_on_critical
        boolean alert_on_high
        string default_scan_profile
        string report_format
        string timezone
        string organization_name
        string api_key
    }

    Notification {
        string id PK
        string user_id FK
        string type
        string title
        string message
        boolean is_read
        string resource_id
        string resource_type
        timestamp created_at
    }

    AuditLog {
        string id PK
        timestamp timestamp
        string user_id FK
        string user_email
        string action
        string resource_type
        string resource_id
        json details
        string ip_address
        string user_agent
        string status
    }
```

---

## 5. Authentication & Authorization Architecture

### 5.1 Zero-Trust Philosophy & Verification Flow
In accordance with capstone cybersecurity requirements:
1. **Frontend Presentation is Untrusted**: Authorization checks (e.g. checkbox consent, scope indicator badges) in React are purely ergonomic UI aids.
2. **Mandatory Domain Scope Cross-Referencing**: When an assessment is requested, the backend extracts the hostname from `targetUrl` and verifies it against the `authorized_scopes` table where `verification_status == 'verified'`.
3. **Explicit Legal Consent Attestation**: The request must carry `authorized: true`. Any omission or false value triggers an immediate `403 Forbidden` response and an immutable audit log entry.
4. **Argon2id Hashing**: Passwords stored using the winner of the Password Hashing Competition (`argon2-cffi`), resistant to GPU/ASIC brute forcing.
5. **Signed JWT Tokens**: Tokens signed with HS256, carrying standard claims (`sub` = user_id, `email`, `role`, `exp`, `iat`).

```mermaid
sequenceDiagram
    autonumber
    actor Assessor as Security Assessor
    participant Browser as React App (Client)
    participant Gateway as FastAPI Router & Auth Deps
    participant Service as AuthService & ScopeValidator
    participant DB as PostgreSQL Database
    participant Audit as AuditLog Table

    Assessor->>Browser: Enters email and password
    Browser->>Gateway: POST /api/v1/auth/login {email, password}
    Gateway->>Service: Authenticate assessor
    Service->>DB: Query User by email
    DB-->>Service: User record + Argon2id hash
    Service->>Service: Verify hash with argon2-cffi
    alt Password Invalid
        Service->>Audit: Record FAILED_LOGIN event
        Service-->>Gateway: Raise InvalidCredentials (401)
        Gateway-->>Browser: 401 Unauthorized envelope
    else Password Valid
        Service->>Service: Generate JWT (HS256, exp 8h)
        Service->>Audit: Record SUCCESSFUL_LOGIN event
        Service-->>Gateway: User profile + Token
        Gateway-->>Browser: 200 OK envelope { user, token }
        Browser->>Browser: Store token in sessionStorage('rs_token')
    end

    Note over Browser, Gateway: Subsequent Protected Requests (e.g. POST /assessments)
    Browser->>Gateway: POST /api/v1/assessments (Authorization: Bearer <token>)
    Gateway->>Gateway: Validate JWT signature & expiration
    Gateway->>DB: Look up caller User
    Gateway->>Gateway: Check Role (must be security_assessor or admin)
    Gateway->>Service: Validate targetUrl hostname & legal attestation
    Service->>DB: Query AuthorizedScope for domain
    alt Domain Not In Scope or Attestation False
        Service->>Audit: Record OUT_OF_SCOPE_REJECTION
        Gateway-->>Browser: 403 Forbidden { code: OUT_OF_SCOPE }
    else Scope Verified & Active
        Service->>DB: Insert Assessment & AssessmentSteps
        Service->>Audit: Record CREATE_ASSESSMENT
        Gateway-->>Browser: 201 Created { data: Assessment }
    end
```

---

## 6. End-to-End Data Flows & Key Operations

### 6.1 Assessment Creation & Telemetry Polling Flow
1. **Form Submission**: User selects target `https://demo.example.com`, scan profile `standard`, and checks legal attestation.
2. **Backend Validation**:
   - `CreateAssessmentRequest` schema validates URL structure.
   - `AssessmentService` parses domain `demo.example.com` and verifies entry in `authorized_scopes`.
   - `AssessmentRepository` checks for existing running assessments on the same target to prevent denial-of-service/conflicts (`409 Conflict`).
3. **Record Creation**: Creates `Assessment` (status `running`, progress `0`) and 5 initial `AssessmentStep` records (`enumeration`, `port_scan`, `vulnerability_probe`, `threat_analysis`, `report_generation`).
4. **Audit**: Emits `CREATE_ASSESSMENT` entry to `audit_logs`.
5. **Frontend Polling**: `useLiveAssessment(id)` polls `GET /api/v1/assessments/{id}` every 4 seconds. Step progression is delivered directly from the database until the status transitions to `completed` or `failed`.

### 6.2 Finding Remediation & Triage Flow
1. **Analyst Action**: Assessor changes finding `f-001` status to `remediated` with verification notes.
2. **RBAC Guard**: Router verifies token role. `viewer` role is rejected with `403 Forbidden`.
3. **Database Update**: Finding `status`, `notes`, and `updated_at` updated.
4. **Audit**: Emits `UPDATE_FINDING_STATUS` to `audit_logs` capturing user ID, previous status, and notes.

### 6.3 Security Reports & Binary Export Floww
1. **Request**: Assessor clicks "Export CSV" or "Export PDF".
2. **Defensive CSV Generation**:
   - Database queries all findings for the target assessment.
   - For CSV output: Every cell value is passed through a formula injection defense sanitizer: any string starting with `=`, `+`, `-`, `@`, `\t`, or `\r` is escaped with a leading single quote (`'`), neutralizing spreadsheet execution attacks (CWE-1236).
   - Streamed with header `Content-Disposition: attachment; filename="report-RS-2026-0024.csv"`.
3. **Executive PDF Generation**:
   - ReportLab dynamically generates a multi-page executive security assessment report.
   - Renders company branding, posture metrics, severity breakdown bar chart, and detailed finding remediation tables.
   - Streamed with `Content-Type: application/pdf`.

---

## 7. Application Security & Defensive Engineering Controls

| Security Control | Implementation Mechanism | Threat Mitigated |
| :--- | :--- | :--- |
| **Zero-Trust Client Model** | Server-side domain parsing & `authorized_scopes` cross-reference | Unauthorized scanning of unapproved targets / rogue usage |
| **SQL Injection Prevention** | SQLAlchemy 2.x parameter-bound queries; no raw string formatting | SQL injection / data compromise (CWE-89) |
| **Password Storage** | Argon2id via `argon2-cffi` with salt and memory-hardness | GPU / rainbow table brute-forcing of credential hashes (CWE-916) |
| **Token Integrity** | PyJWT with minimum 32-character secret, algorithm pinning (HS256) | Token forgery / privilege escalation (CWE-345) |
| **Information Leakage Defense** | Central FastAPI exception handler catch-all; unhandled errors masked to generic 500 messages | Stack trace / internal infrastructure disclosure (CWE-209) |
| **Formula Injection Defense** | Cell sanitizer in report exporter prepends `'` to dangerous symbols (`=`, `+`, `-`, `@`, `\t`, `\r`) | Spreadsheet formula injection in exported CSVs (CWE-1236) |
| **Correlation & Auditing** | `SecurityAndCorrelationMiddleware` assigns `x-request-id` to every request and logs mutations | Inability to attribute security incidents or trace faults (CWE-778) |
| **HTTP Security Headers** | Injected via middleware: `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Strict-Transport-Security`, `Content-Security-Policy` | Clickjacking, MIME sniffing, downgrade attacks |
| **CORS Policy** | Explicit origin allowlist validated in Pydantic settings | Cross-origin request forgery / data leakage from rogue origins |
| **Input Validation** | Pydantic v2 schemas validating formats, types, and bounds before handler execution | Parameter tampering, buffer overruns, type confusion |

---

## 8. Milestone Implementation Order (Prompts B2 to B16)

The development roadmap is structured into 15 sequential increments matching prompts B2 through B16:

- **B2: Development Environment & Containerized Database Setup**
  - Create `docker-compose.yml` defining PostgreSQL 16 Alpine with health check and persistent volumes.
  - Create database bootstrap scripts and verify containerized connection parameters.
  - Align root and backend `.env` / `.env.example` configurations.

- **B3: Database Configuration, Session Management & Migrations**
  - Implement async engine session maker in `backend/app/db/session.py`.
  - Configure Alembic migration environment (`backend/alembic/env.py`) supporting both async and sync migrations.
  - Verify migration execution and rollback capabilities.

- **B4: Database Models & Relational Schema**
  - Implement and verify SQLAlchemy 2.0 models: `User`, `AuthorizedScope`, `Assessment`, `AssessmentStep`, `Finding`, `Asset`, `Report`, `Notification`, `UserSettings`, `AuditLog`.
  - Establish foreign key relationships, cascade behaviors, and indexes.

- **B5: Security Core, Cryptography & Config**
  - Setup Pydantic `Settings` with strict environment variable validation.
  - Implement Argon2id password hashing and PyJWT token generation/verification utilities.
  - Implement `SecurityAndCorrelationMiddleware` for `x-request-id` and security headers.

- **B6: Authentication & Authorization API**
  - Implement `POST /api/v1/auth/login`, `POST /api/v1/auth/logout`, `GET /api/v1/auth/me`.
  - Implement `get_current_user` and `require_role(...)` FastAPI dependencies.
  - Log all login attempts (success and failure) to the audit log.

- **B7: Assessment Management API**
  - Implement `GET /api/v1/assessments` (filtering, pagination, sorting).
  - Implement `GET /api/v1/assessments/{id}` (complete step progression).
  - Implement `POST /api/v1/assessments` with zero-trust scope verification and legal attestation enforcement.
  - Implement `POST /api/v1/assessments/{id}/cancel` with state conflict checks.

- **B8: Vulnerability Findings API**
  - Implement `GET /api/v1/findings` (multi-factor filtering: severity, status, verification, assessmentId, search).
  - Implement `GET /api/v1/findings/{id}`.
  - Implement `PATCH /api/v1/findings/{id}/status` with RBAC restriction (`viewer` denied) and audit tracking.

- **B9: Attack Surface Assets API**
  - Implement `GET /api/v1/assets` (paginated inventory with scope and type filters).
  - Implement `GET /api/v1/assets/{id}` (ports, services, technologies, risk scores).

- **B10: Security Reports & Binary Exports API**
  - Implement `GET /api/v1/reports` and `GET /api/v1/reports/{assessmentId}`.
  - Implement `GET /api/v1/reports/{assessmentId}/export?format=csv` with CWE-1236 formula defense.
  - Implement `GET /api/v1/reports/{assessmentId}/export?format=pdf` using ReportLab for executive binary PDF generation.

- **B11: Notifications & User Settings API**
  - Implement `GET /api/v1/notifications`, `POST /api/v1/notifications/{id}/read`, `POST /api/v1/notifications/read-all`.
  - Implement `GET /api/v1/settings` and `PATCH /api/v1/settings`.

- **B12: Security Posture Dashboard API**
  - Implement `GET /api/v1/dashboard/stats` aggregating real posture score, active scan counts, and severity distribution.

- **B13: Audit Logging & Security Controls Verification**
  - Implement immutable `AuditLog` persistence service.
  - Verify error masking and unhandled exception interception.
  - Verify security headers on all responses.

- **B14: Database Seeding & Baseline Fixtures**
  - Implement `seed_database()` populating baseline users (Admin, Assessor, Viewer), verified authorized scopes, realistic assessments, findings, assets, and notifications.

- **B15: Automated Backend Test Suite**
  - Execute and expand pytest test suite (ensuring 100% pass rate across auth, assessments, findings, assets, reports, security controls, and audit logging).

- **B16: Frontend Integration & End-to-End Verification**
  - Configure frontend `.env` to route requests to the live backend (`VITE_USE_MOCK=false`).
  - Execute end-to-end integration tests (Playwright and manual browser verification) validating login, scan initiation, telemetry polling, finding triage, and export downloading.

---

## 9. Local Environment & Tooling Verification Status

| Tool / Technology | Required Version | Installed Version | Status | Action Plan / Remediation |
| :--- | :--- | :--- | :--- | :--- |
| **Python** | 3.11+ | `Python 3.11.9` | Verified | Standard runtime in virtual environment |
| **Pip** | Compatible | `pip 24.0` | Verified | Active in `.venv` |
| **Node.js** | 20+ | `v22.2.0` | Verified | Ready for frontend execution |
| **npm** | 10+ | `10.7.0` | Verified | Uses repository `package-lock.json` |
| **Git** | Any modern | `git version 2.55.0.windows.5` | Verified | Version control active |
| **Docker** | Any modern | `Docker version 29.7.2` | Verified | Available for containerization |
| **Docker Compose**| Any modern | `Docker Compose v5.4.0` | Verified | Available for running PostgreSQL |
| **PostgreSQL (psql)**| 15+ | Not installed locally | Addressed via Docker | Plan to run PostgreSQL 16 via Docker Compose (Port 5432) |
| **Pytest Suite** | Backend tests | 39 test cases | Verified (39 passed) | Executed in virtual environment |
| **Vitest Suite** | Frontend tests| 87 test cases | Verified (87 passed) | Executed via npm test runner |

---

## 10. Open Questions, Trade-offs & Risks

1. **Port Synchronization**:
   - The root `.env.example` lists `VITE_API_BASE_URL=http://localhost:8080/api/v1`, while `backend/.env.example` defaults to `PORT=8000`.
   - *Recommendation*: Standardize on `http://localhost:8000/api/v1` or configure Vite reverse proxy (`/api/v1` -> `http://127.0.0.1:8000/api/v1`) to avoid cross-origin and port mismatch confusion during local development.
2. **PostgreSQL vs SQLite for CI/CD**:
   - The backend currently supports SQLite (`sqlite+aiosqlite`) as well as PostgreSQL (`postgresql+psycopg`).
   - *Recommendation*: Keep PostgreSQL containerized via Docker Compose as the primary production-grade capstone target, while maintaining SQLite fallback for lightweight rapid automated unit test isolation.
3. **Session Persistence**:
   - The frontend stores the token in `sessionStorage` (`rs_token`). If the user opens a new browser tab, session re-authentication is required.
   - *Decision*: Keep `sessionStorage` for defense-in-depth against tab-hopping session hijacking in capstone demonstrations, matching current `client.ts` expectations.
