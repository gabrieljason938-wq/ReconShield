# ReconShield — Ethical Hacking & Attack Surface Management Platform

[![TypeScript](https://img.shields.io/badge/TypeScript-5.x-blue.svg)](https://www.typescriptlang.org/)
[![React](https://img.shields.io/badge/React-19-61dafb.svg)](https://react.dev/)
[![Vite](https://img.shields.io/badge/Vite-8.x-646CFF.svg)](https://vitejs.dev/)
[![TailwindCSS](https://img.shields.io/badge/TailwindCSS-4.x-38B2AC.svg)](https://tailwindcss.com/)
[![Playwright](https://img.shields.io/badge/Playwright-E2E-45ba4b.svg)](https://playwright.dev/)
[![Vitest](https://img.shields.io/badge/Vitest-Unit%20%26%20A11y-729B1B.svg)](https://vitest.dev/)
[![WCAG 2.1 AA](https://img.shields.io/badge/Accessibility-WCAG%202.1%20AA-success.svg)](https://www.w3.org/WAI/WCAG21/quickref/)

**ReconShield** is an ethical hacking and attack surface management frontend. It provides security assessors, penetration testers, and security engineers with real-time perimeter discovery, active vulnerability telemetry, CVE/CVSS severity triage, and ISO 216 (A4) printable security reports.

---

## 1. Quick Start & Standard Development Startup (Docker Compose)

ReconShield provides a complete multi-container development environment powered by Docker Compose. Starting the platform spins up the **PostgreSQL 16** database, the **FastAPI Backend**, the **Assessment Engine Worker**, and the **React + Vite Frontend** with active container health monitoring, ordered dependencies, and persistent volumes.

### 1.1 One-Click Windows Launchers (`start.bat` & `start-reconshield.ps1`)

For Windows users, ReconShield provides automated one-click launchers that verify `.env`, auto-detect native Docker Desktop or WSL2 Docker, start all required containers, wait for healthchecks, run database migrations, and open the platform in your browser.

```cmd
:: Standard start (PostgreSQL, Backend API, Assessment Engine Worker, Frontend)
start.bat

:: Start with controlled vulnerability lab targets (HTTP/HTTPS, legacy TCP, hardened control)
start.bat lab

:: Seed demo vulnerability and asset data
start.bat seed

:: Combinable flags (e.g. lab targets + seed demo records)
start.bat lab seed

:: Stop all containers safely while preserving persistent database volumes
stop.bat
```

**PowerShell Equivalent (`start-reconshield.ps1`):**
```powershell
.\start-reconshield.ps1           # Standard startup
.\start-reconshield.ps1 -Lab      # With lab targets
.\start-reconshield.ps1 -Seed     # With demo records
.\start-reconshield.ps1 -Stop     # (or .\stop-reconshield.ps1)
```

- **First-Run Build Time:** First startup typically takes 2–3 minutes while Docker images are built (Python slim backend & worker, Node 22 Vite frontend production build). Subsequent startups take 5–10 seconds.
- **Default URLs:**
  - Frontend Application: [`http://localhost:5173`](http://localhost:5173)
  - Interactive API Docs: [`http://localhost:8000/docs`](http://localhost:8000/docs)
  - Diagnostic Health Check: [`http://localhost:8000/api/health`](http://localhost:8000/api/health)
  - Lab Targets (when started with `lab`): `http://localhost:8081` (misconfigured HTTP), `https://localhost:8443` (misconfigured SSL), `http://localhost:8082` (hardened control), ports `2121` (FTP), `2222` (SSH), `2525` (SMTP).

**Troubleshooting:**
- **Docker Daemon Not Running:** The launchers detect whether Docker Desktop is installed on Windows and launch it automatically, waiting up to 120s for the daemon. If using WSL2 Docker, the launcher automatically starts the WSL service (`wsl -u root service docker start`).
- **Port Already In Use:** If ports `5173`, `8000`, or `5432` are in use by host processes, update `FRONTEND_PORT`, `BACKEND_PORT`, or `POSTGRES_PORT` in `.env`.
- **Localhost Not Reachable from WSL:** In some WSL2 networking configurations where Windows localhost forwarding is disabled, the launcher automatically detects the active WSL virtual IP (`wsl hostname -I`) and provides working direct URLs (e.g. `http://<WSL_IP>:5173`).

### 1.2 Prerequisites
- **Docker Engine**: 24+ and **Docker Compose** v2+ (or Docker Desktop)
- *Optional for host-native development*: Python 3.11+ and Node.js 20+

### 1.3 Five-Minute Setup (CLI)
```bash
# 1. Clone the repository
git clone https://github.com/reconshield/reconshield.git
cd reconshield

# 2. Copy environment configuration
cp .env.example .env

# 3. Launch platform containers in the background
docker compose up -d

# 4. Run database migrations inside the backend container
docker compose exec backend alembic -c backend/alembic.ini upgrade head

# 5. Seed idempotent development accounts (and optional demo records)
docker compose exec backend python scripts/seed_dev.py --with-demo
```

### 1.3 Service URLs & Development Accounts
Once running and healthy:
- **Frontend Application**: [`http://localhost:5173`](http://localhost:5173)
- **FastAPI REST API**: [`http://localhost:8000`](http://localhost:8000)
- **Interactive OpenAPI Docs**: [`http://localhost:8000/docs`](http://localhost:8000/docs)
- **Database (PostgreSQL)**: `localhost:5432` (credentials configured in `.env`)

**Development Account Credentials:**
Configure `SEED_ADMIN_PASSWORD`, `SEED_ASSESSOR_PASSWORD`, and `SEED_VIEWER_PASSWORD` in `.env` (or let `scripts/seed_dev.py` auto-generate compliant one-time passwords for local development; seeding is strictly disabled in production):
| Role | Default Email (`SEED_*_EMAIL`) | Access Privileges |
| :--- | :--- | :--- |
| **Administrator** | `admin@reconshield.io` | Full administrative capabilities, scope creation |
| **Security Assessor** | `assessor@reconshield.io` | Scan execution, triage, finding status updates |
| **Auditor / Viewer** | `viewer@reconshield.io` | Read-only observation of findings and reports |

### 1.4 Container Management & Data Persistence
```bash
# Check service health status
docker compose ps

# View container logs
docker compose logs -f backend
docker compose logs -f frontend

# Restart services without data loss (data resides in named volume reconshield_pgdata)
docker compose restart

# Stop containers (preserves database volume)
docker compose down

# Stop containers and remove volumes (destructive reset)
docker compose down -v
```

---

## 2. Local Host Development (Without Docker)

If developing outside Docker containers:

### 2.1 Backend Setup
```bash
python -m venv backend/.venv
.\backend\.venv\Scripts\Activate.ps1   # Windows PowerShell
pip install -r backend/requirements.txt
cp .env.example .env
backend\.venv\Scripts\alembic.exe -c backend\alembic.ini upgrade head
backend\.venv\Scripts\python.exe scripts\seed_dev.py --with-demo
backend\.venv\Scripts\uvicorn.exe backend.app.main:app --host 0.0.0.0 --port 8000 --reload
```

### 2.2 Frontend Setup
```bash
npm install
npm run dev
```

The frontend local server runs on [`http://localhost:5173`](http://localhost:5173).

---

## 3. Available Frontend Scripts

| Command | Description |
| :--- | :--- |
| `npm run dev` | Starts the Vite local development server with Hot Module Replacement (HMR). |
| `npm run build` | Type-checks with `tsc` and compiles production bundle to `/dist`. |
| `npm run preview` | Serves the production build locally for verification. |
| `npm test` | Runs all 14 Vitest test suites (87 tests) including unit, component, and axe-core accessibility audits. |
| `npm run test:e2e` | Executes Playwright end-to-end tests across all 5 primary user workflows. |
| `npm run lint` | Runs `eslint` and `oxlint` against all source code. |
| `npm run format` | Formats all code with Prettier. |

---

## 3. Connecting to the Real ReconShield Backend

The application is architected with a transparent data layer separating the presentation UI from the transport client.

### 3.1 Environment Configuration (`.env`)

Configure `.env` using `.env.example` as a template:

```env
# 1. Real ReconShield Engine API Root Endpoint
VITE_API_BASE_URL=http://localhost:8080/api/v1

# 2. Mock Mode Switch: 'false' for live HTTP requests; 'true' for in-memory mock engine
VITE_USE_MOCK=false
```

### 3.2 Mock Mode vs. Real Engine

- **Mock Mode (`VITE_USE_MOCK=true`)**: Routes all calls to `src/api/mock/engine.ts`. Simulates network latency (120ms–450ms), persists mutations in memory, and drives a live 100-second 5-stage scan simulation (`a-003`).
- **Real Backend (`VITE_USE_MOCK=false`)**: Routes all calls to `src/api/client.ts`. Dispatches real HTTP requests with `Authorization: Bearer <token>`, validates responses at runtime using Zod schemas, enforces a 15-second request timeout, and triggers global error handlers on failure.

### 3.3 Zero-Trust Client Authorization Architecture

> [!IMPORTANT]
> **The UI never trusts the client for authorization.**
>
> 1. **Scope Checks & Domain Permitted Boundaries**: Scope validation in the UI is purely ergonomic. The backend independently verifies that the requested `targetUrl` belongs to the tenant's verified scope database. Requests outside verified scope receive HTTP `403 FORBIDDEN` (`OUT_OF_SCOPE`).
> 2. **Authorization Attestation**: When starting an assessment, `authorized: boolean` must be explicitly submitted. The backend rejects any scan attempt where authorization is unverified.
> 3. **Role-Based Access Control**: Mutations (launching scans, updating finding statuses, editing scope) require `ASSESSOR` or `ADMIN` roles validated server-side.
> 4. **Session Expiry**: When the JWT expires, the backend responds with HTTP `401 UNAUTHORIZED`. The client automatically dispatches `auth:unauthorized`, prompts a toast notification, and redirects to `/login`.

### 3.4 API Contract & OpenAPI Specification

- **REST API Contract**: [`API_CONTRACT.md`](./API_CONTRACT.md)
- **OpenAPI 3.0.3 Specification**: [`openapi.yaml`](./openapi.yaml) (and [`docs/openapi.yaml`](./docs/openapi.yaml))

---

## 4. Robustness & Security Architecture

1. **Error Boundaries**: Unhandled presentation errors are caught by [`src/components/ui/ErrorBoundary.tsx`](./src/components/ui/ErrorBoundary.tsx), rendering a dark tactical error fallback with diagnostics disclosure, reload actions, and safe state recovery without crashing the page.
2. **Global Fetch Error Handler & Timeouts**: `src/api/client.ts` enforces a default **15,000ms request timeout** using `AbortController`. Aborts and transport disconnects surface as typed `ApiError` instances and dispatch global `'api:error'` events.
3. **Safe Text Rendering (XSS Protection)**: Technical evidence, socket hex dumps, terminal logs, and assessor notes render exclusively via text nodes in [`CodeBlock.tsx`](./src/components/ui/CodeBlock.tsx). `dangerouslySetInnerHTML` is strictly prohibited throughout the entire codebase.
4. **Formula Injection Guard**: CSV export in `src/lib/csv.ts` sanitizes all dynamic spreadsheet values by prefixing cells starting with `=`, `+`, `-`, or `@` with a single quote.
5. **Print-Optimized A4 Stylesheet**: `/reports/:id` includes specialized `@media print` CSS delivering clean ISO 216 (A4) documents with page-break protection for tables and evidence blocks.

---

## 5. Folder Structure

```
├── .env.example                  # Environment configuration template
├── API_CONTRACT.md               # Definitive REST API contract
├── openapi.yaml                  # OpenAPI 3.0.3 specification for backend validation
├── playwright.config.ts          # Playwright test configuration
├── vitest.config.ts              # Vitest test configuration (Axe-core + happy-dom)
│
├── docs/
│   ├── openapi.yaml              # Documentation copy of OpenAPI spec
│   └── fidelity/                 # Design fidelity verification suite
│       ├── FIDELITY.md           # Visual regression and fidelity audit report
│       ├── app/                  # 23 Playwright captures (1440px desktop & 390px mobile)
│       └── stitch/               # 18 downloaded Stitch design references
│
├── e2e/
│   └── reconshield.spec.ts       # 5 Playwright end-to-end user workflows
│
├── scripts/
│   └── capture-fidelity.js       # Automated screenshot comparison script
│
└── src/
    ├── api/                      # Data layer (client, mock engine, schemas, hooks)
    │   ├── client.ts             # Real HTTP client with timeouts & Zod validation
    │   ├── errors.ts             # Typed ApiError model and error classifications
    │   ├── schemas.ts            # Zod validation schemas for all domain entities
    │   ├── hooks/                # TanStack Query custom hooks
    │   └── mock/                 # In-memory mock simulation engine
    ├── components/
    │   ├── layout/               # AppLayout, Sidebar, Navbar, MobileDrawer
    │   └── ui/                   # Reusable design system primitives & ErrorBoundary
    ├── features/                 # Domain feature modules (auth, dashboard)
    ├── pages/                    # Route page components
    │   ├── __tests__/            # Page unit & axe-core accessibility test suites
    │   ├── Dashboard.tsx         # Security posture overview & recent scans
    │   ├── AssessmentsPage.tsx   # Filterable assessment history table
    │   ├── NewAssessmentPage.tsx # Assessment wizard with scope & authorization checks
    │   ├── AssessmentProgressPage.tsx # Live pipeline stepper & telemetry stream
    │   ├── AssetsPage.tsx        # Attack surface discovery & inventory
    │   ├── VulnerabilitiesPage.tsx   # Findings table with severity filters
    │   ├── VulnerabilityDetailPage.tsx # 10 diagnostic sections & triage actions
    │   ├── ReportsPage.tsx       # Reports hub
    │   ├── ReportDetailPage.tsx  # Executive posture scorecard & A4 printable preview
    │   ├── SettingsPage.tsx      # Assessor preferences & authorized scope management
    │   └── LoginPage.tsx         # Authentication screen with 5 preview states
    ├── context/                  # Toast notifications & UI context
    ├── lib/                      # Utilities (csv export, cn helper, formatting)
    └── styles/                   # Design system tokens and custom CSS
```

---

## 6. Screenshot Gallery of Main Screens

### 6.1 Authentication Screen (`/login`)
*Tactical login card with authentication preview matrix, password visibility toggle, and trust badges.*

| Desktop (1440px) | Mobile (390px) |
| :--- | :--- |
| ![Login Desktop](./docs/fidelity/app/login-1440px.png) | ![Login Mobile](./docs/fidelity/app/login-390px.png) |

---

### 6.2 Security Posture Dashboard (`/`)
*4 KPI metrics, circular Security Posture gauge, vulnerability distribution chart, and recent scan runs.*

| Desktop (1440px) | Mobile (390px) |
| :--- | :--- |
| ![Dashboard Desktop](./docs/fidelity/app/dashboard-1440px.png) | ![Dashboard Mobile](./docs/fidelity/app/dashboard-390px.png) |

---

### 6.3 Assessments History (`/assessments`)
*Searchable assessment records, status filter dropdowns, C/H/M/L severity breakdown chips, and retry modal.*

| Desktop (1440px) | Mobile (390px) |
| :--- | :--- |
| ![Assessments Desktop](./docs/fidelity/app/assessments-history-1440px.png) | ![Assessments Mobile](./docs/fidelity/app/assessments-history-390px.png) |

---

### 6.4 New Assessment Wizard (`/assessments/new`)
*Profile selection cards, scope envelope parameters, permitted boundaries callout, and legal authorization check.*

| Desktop (1440px) | Mobile (390px) |
| :--- | :--- |
| ![New Assessment Desktop](./docs/fidelity/app/new-assessment-1440px.png) | ![New Assessment Mobile](./docs/fidelity/app/new-assessment-390px.png) |

---

### 6.5 Assessment Progress & Telemetry Stream (`/assessments/a-003`)
*5-stage live progression stepper, active probe timer, and live streaming telemetry log.*

| Desktop (1440px) | Mobile (390px) |
| :--- | :--- |
| ![Progress Desktop](./docs/fidelity/app/assessment-progress-1440px.png) | ![Progress Mobile](./docs/fidelity/app/assessment-progress-390px.png) |

---

### 6.6 Attack Surface Assets Inventory (`/assets`)
*Asset topology table, open service ports, scope indicators with lock tooltips, and detail side panel.*

| Desktop (1440px) | Mobile (390px) |
| :--- | :--- |
| ![Assets Desktop](./docs/fidelity/app/assets-1440px.png) | ![Assets Mobile](./docs/fidelity/app/assets-390px.png) |

---

### 6.7 Vulnerabilities Table (`/vulnerabilities`)
*Severity filter tabs, CVE taxonomy, CVSS score badges, and finding triage statuses.*

| Desktop (1440px) | Mobile (390px) |
| :--- | :--- |
| ![Vulnerabilities Desktop](./docs/fidelity/app/vulnerabilities-1440px.png) | ![Vulnerabilities Mobile](./docs/fidelity/app/vulnerabilities-390px.png) |

---

### 6.8 Vulnerability Diagnostic Detail (`/vulnerabilities/f-001`)
*10 diagnostic sections: Executive summary, socket telemetry, impact matrix, remediation guide, and triage actions rail.*

| Desktop (1440px) | Mobile (390px) |
| :--- | :--- |
| ![Detail Desktop](./docs/fidelity/app/vulnerability-detail-1440px.png) | ![Detail Mobile](./docs/fidelity/app/vulnerability-detail-390px.png) |

---

### 6.9 Reports Hub (`/reports`) & Executive Report Preview (`/reports/RS-2026-0024`)
*ISO A4 print-ready report, SHA-256 cryptographic signature block, formula-safe CSV export, and technical appendix.*

| Reports Hub (1440px) | Report Preview (1440px) |
| :--- | :--- |
| ![Reports Hub](./docs/fidelity/app/reports-1440px.png) | ![Report Detail](./docs/fidelity/app/report-detail-1440px.png) |

---

### 6.10 Settings & Authorized Scope Management (`/settings`)
*Profile settings, 4-bar password strength meter, notification matrix, scan defaults, and active sessions.*

| Desktop (1440px) | Mobile (390px) |
| :--- | :--- |
| ![Settings Desktop](./docs/fidelity/app/settings-1440px.png) | ![Settings Mobile](./docs/fidelity/app/settings-390px.png) |

---

## 7. ReconShield Security Assessment Engine

ReconShield features an end-to-end, non-intrusive, authorized-only assessment engine designed for external attack surface management:

### 7.1 Key Capabilities & Architectural Safeguards
- **5-Stage Pipeline**: Target Scope & Ownership Verification -> DNS Enumeration -> Extended Service & Web Discovery -> Vulnerability Intelligence -> Executive Risk Scoring & Report Compilation.
- **Single Audited Network Gateway**: Every outbound request routes exclusively through `AuditedNetworkClient` (`backend/app/engine/net.py`) with token-bucket rate limiting (5.0 RPS), concurrency bounds (max 5 per job), decompression bomb guards (10MB ceiling), and recursive secret scrubbing (URLs, Bearer tokens, cookies).
- **Zero-Trust SSRF Defense**: Eliminates DNS rebinding TOCTOU attacks via pre-connect IP pinning; strictly denies connections to loopback (`127.0.0.0/8`), RFC 1918 private subnets, link-local, and cloud metadata (`169.254.169.254`, `100.100.100.200`, `fd00:ec2::254`).
- **Two-Factor Ownership Verification**: Targets require DNS TXT (`_reconshield-verify.<host>`) or HTTP challenge file (`/.well-known/reconshield-verification.txt`) before scanning. Out-of-scope or unverified discovered hosts are tagged as `requires_authorization` and left untouched.
- **Offline Vulnerability Intelligence & CVE Sync Boundary**: Correlates normalized technology signatures (Apache, Nginx, OpenSSH, PHP, vsftpd) against a local offline cache (`cve_cache` table, 30 curated high-fidelity advisories, snapshot date: `2026-11-20 UTC`) with CVSS v3.1 base scores, conservative SemVer matching, and Linux distribution backporting disclaimers. The assessment pipeline **never queries NVD or external feeds at runtime**. An offline sync utility (`backend/app/services/nvd_sync.py`, CLI: `python -m app.cli sync-cves`) is available to synchronize NVD API 2.0 and CISA KEV feeds, but it was **not** run during deployment or testing to preserve strict execution isolation.
- **Deterministic Posture Scoring**: Computes a 0–100 posture score and assigns an executive grade (A through F) with category-bounded caps and honest "Not enough data" thresholds (< 3 checks).
- **Multi-Format Reports**: Generates executive PDF reports via ReportLab, formula-injection-safe CSV files, and structured JSON snapshots.
- **Abuse Prevention & Quotas**: Global and per-user concurrency caps (HTTP 429), daily scan limits (HTTP 429), minimum target interval cooldowns (HTTP 409), and an administrative emergency kill-switch (`POST /api/v1/admin/kill-switch`, HTTP 403) with immutable audit logging.

### 7.2 Controlled Test Lab & Verification Suite
Launch the controlled lab target composition:
```bash
docker compose -f docker-compose.yml -f docker-compose.lab.yml --profile lab up -d
```
Controlled lab targets provided:
1. `lab-misconfigured-http` (`:8081`): Missing security headers, permissive CORS, insecure cookie flags, version banners, `/.git/HEAD` exposure, mixed content, and stack trace disclosure.
2. `lab-misconfigured-https` (`:8443`): Expired, self-signed TLS certificate for `misconfigured.reconshield.local`.
3. `lab-legacy-tcp` (`:2222`, `:2121`, `:2525`): Service banner listeners (OpenSSH 7.4p1, vsftpd 2.3.4, Postfix).
4. `lab-hardened-control` (`:8082`, `:8444`): HTTP 301 redirect to hardened HTTPS with full security headers, strict cookies, and `security.txt`.

---

## 8. Comprehensive Test & Verification Commands

```bash
# 1. Run all backend tests (engine, pipeline, worker, security controls, lab integration)
backend\.venv\Scripts\python.exe -m pytest backend/tests -v

# 2. Run AST Network Import Guard (verifies zero unauthorized network library imports in engine)
backend\.venv\Scripts\python.exe -m pytest backend/tests/test_engine_net.py -v

# 3. Run Controlled Lab Integration Test Suite (Phase P7)
backend\.venv\Scripts\python.exe -m pytest backend/tests/test_lab_integration.py -v

# 4. Run Static Code Quality & Linting (Ruff)
backend\.venv\Scripts\python.exe -m ruff check backend

# 5. Run Static Application Security Testing (Bandit)
backend\.venv\Scripts\python.exe -m bandit -r backend/app -x backend/app/tests

# 6. Run Dependency Vulnerability Audit (pip-audit)
backend\.venv\Scripts\python.exe -m pip_audit

# 7. Run Frontend Unit & Accessibility Test Suite (Vitest)
npm run test:unit
# or
npx vitest run
```

---

## 9. Engineering Documentation Index

- [Technical Assessment Methodology](file:///docs/METHODOLOGY.md): Comprehensive 5-stage pipeline details, audited network gateway mechanics, and posture scoring formula.
- [Ethics, Limits & Safety Rules](file:///docs/ETHICS_AND_LIMITS.md): Hard non-intrusive safety rules, ownership verification protocols, and scope boundaries.
- [OWASP Top 10 & CWE Mapping](file:///docs/OWASP_MAPPING.md): Detailed taxonomy mapping of all ReconShield checks to OWASP 2021 and CWE categories.
- [System Architecture & Design](file:///docs/ARCHITECTURE.md): System topology, Mermaid diagrams, data models, and container sandboxing.
- [Engine Accuracy & Benchmark Report](file:///docs/ENGINE_ACCURACY.md): Quantitative true positive / false positive measurements (100% precision and recall on controlled ground truth).
- [Engine Phase Progress Tracker](file:///docs/ENGINE_PROGRESS.md): Chronological implementation log across all phases P0 through P8.
- [Worker Isolation Specification](file:///docs/WORKER_ISOLATION.md): Container hardening, dropped capabilities, and ephemeral storage limits.

