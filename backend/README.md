# ReconShield — Backend Assessment Engine Foundation

ReconShield is an ethical hacking and attack surface management platform for authorized website security assessments.

This service implements the complete **Backend Foundation Milestone**, providing a zero-trust REST API, PostgreSQL/SQLite database layer via SQLAlchemy 2.x, Alembic schema migrations, Argon2id password hashing, PyJWT bearer token authorization, audit logging, and security controls.

---

## 1. Technology Stack

- **Runtime**: Python 3.11+
- **Framework**: FastAPI (async ASGI)
- **Database & ORM**: PostgreSQL / SQLite with SQLAlchemy 2.x and async engines (`psycopg3`, `asyncpg`, `aiosqlite`)
- **Schema Migrations**: Alembic
- **Validation**: Pydantic v2 + `pydantic-settings`
- **Security & Cryptography**:
  - `argon2-cffi` (Argon2id password hashing)
  - `pyjwt` (HS256 JWT bearer token issuance and validation)
- **Reporting & Exports**: ReportLab (executive PDF generation) and streaming CSV with formula injection defense
- **Testing**: `pytest` + `pytest-asyncio` + `httpx`

---

## 2. Architecture & Layering

Strict separation of concerns is enforced across the codebase:

```
Route Handlers (backend/app/api/v1/)
       ↓
Schema Validation & Envelopes (backend/app/schemas/)
       ↓
Service Layer & Security Controls (backend/app/services/)
       ↓
Database Repositories & SQL (backend/app/repositories/)
       ↓
Database Models (backend/app/models/) & Session Management
```

- **Zero Business Logic in Route Handlers**: Route handlers only unpack requests, call service methods, and return typed API envelopes.
- **Server-Side Authorization**: The frontend is considered untrusted. Scope validation, authorization attestations, and RBAC roles are independently re-verified on every mutation.
- **Audit Logging**: All authentication attempts, scope rejections, assessment state changes, and remediation updates are immutably logged to the database.

---

## 3. Quick Start & Setup

### 3.1 Standard Development Startup (Docker Compose)
From the repository root:
```bash
# 1. Copy environment configuration
cp .env.example .env

# 2. Start services (PostgreSQL 16, FastAPI backend, React frontend)
docker compose up -d

# 3. Apply database migrations inside the backend container
docker compose exec backend alembic -c backend/alembic.ini upgrade head

# 4. Seed development users (and optional demo records)
docker compose exec backend python scripts/seed_dev.py --with-demo
```

### 3.2 Local Host Development (Without Docker)

#### Prerequisites
- Python 3.11+
- Node.js 20+ (for the frontend)

#### Virtual Environment & Dependencies
```bash
# From repository root:
python -m venv backend/.venv

# Activate virtual environment (Windows PowerShell):
.\backend\.venv\Scripts\Activate.ps1

# Install dependencies:
pip install -r backend/requirements.txt
```

#### Configuration
Copy `.env.example` to `.env` and review configuration values:
```bash
cp .env.example .env
```

Key environment variables:
- `JWT_SECRET_KEY`: Cryptographic signing key for JWT tokens.
- `DATABASE_URL`: Database connection string (`sqlite+aiosqlite:///./reconshield.db` for local SQLite development, `postgresql+psycopg://user:password@localhost:5432/reconshield` for PostgreSQL).
- `PORT`: HTTP port (defaults to `8000`).
- `CORS_ORIGINS`: Allowed origins for cross-origin requests.

#### Database Migrations & Seeding
```bash
# Run migrations
backend\.venv\Scripts\alembic.exe -c backend\alembic.ini upgrade head

# Seed baseline users (admin, assessor, viewer) and demo records
backend\.venv\Scripts\python.exe scripts/seed_dev.py --with-demo
```

#### Running the Server
```bash
backend\.venv\Scripts\uvicorn.exe backend.app.main:app --host 0.0.0.0 --port 8000 --reload
```

Interactive OpenAPI Swagger UI is available at:
`http://127.0.0.1:8000/api/docs`

---

## 4. Test Suite Execution

Run the comprehensive pytest suite:
```bash
cd backend
$env:PYTHONPATH=".."
.\.venv\Scripts\pytest.exe -v
```

All 39 backend test cases execute in isolated temporary database sessions:
- `test_auth.py`: Authentication, JWT issuance, profile lookup, logout audit.
- `test_assessments.py`: Scope checks, conflict checks, attestation, lifecycle progression, cancellation.
- `test_findings.py`: Multi-factor filtering, triage, RBAC updates.
- `test_assets.py`: Discovery inventory, scope classification.
- `test_reports.py`: Safe CSV formula protection, binary PDF generation.
- `test_settings.py`: Assessor preferences and scan profile defaults.
- `test_dashboard.py`: Real posture score calculation and severity distribution.
- `test_security_controls.py`: HTTP security headers, correlation IDs, password hashing.
- `test_audit_log.py`: Security audit log integrity and persistence across failures.

---

## 5. Administrator Bootstrap Command

ReconShield provides a documented one-time command to bootstrap or promote the initial administrator account (never an unauthenticated public endpoint):

```bash
cd backend
$env:PYTHONPATH=".."

# Interactive prompt for password:
.\.venv\Scripts\python.exe -m backend.app.commands.bootstrap_admin --email admin@reconshield.io --name "System Administrator"

# Or via explicit arguments / environment variables:
$env:ADMIN_BOOTSTRAP_PASSWORD="<your-strong-admin-password>"
.\.venv\Scripts\python.exe -m backend.app.commands.bootstrap_admin --email admin@reconshield.io --name "System Administrator"
```

The bootstrap command validates password complexity, creates or promotes the account, associates the `ADMIN` role, and records a security audit event.

---

## 6. Authentication & Authorization Architecture

### 6.1 Endpoints
- `POST /api/auth/register`: Creates new tenant users (strictly assigned the read-only `VIEWER` role by default).
- `POST /api/auth/login`: Authenticates with Argon2id constant-time verification. Issues short-lived JWT in response body and httpOnly SameSite=Lax cookie with CSRF token.
- `POST /api/auth/logout`: Revokes current token `jti` in `revoked_tokens` table and clears cookies.
- `GET /api/auth/me`: Returns current user identity, role, and avatar metadata.
- `POST /api/auth/change-password`: Verifies current password, enforces password complexity, updates hash, and revokes session token.
- `GET /api/users`: Admin-only directory listing with filtering and pagination.
- `GET /api/users/{id}`: Admin-only profile inspection.
- `PATCH /api/users/{id}/role`: Admin-only role assignment (ADMIN, ASSESSOR, VIEWER); protects last active administrator from demotion.
- `PATCH /api/users/{id}/status`: Admin-only activation/deactivation; prevents self-deactivation and deactivating the last active administrator.

### 6.2 Security Controls
- **Argon2id**: Memory-hard hashing (`m=65536, t=3, p=4`) resisting GPU/ASIC brute forcing.
- **Timing Defense**: Dummy Argon2id verification when user does not exist to prevent user enumeration timing attacks.
- **Token Claims & Lifecycle**: Signed JWTs contain `sub`, `role`, `email`, `name`, `jti`, `iat`, `exp`.
- **Double-Submit CSRF**: When cookie authentication is used on state-changing requests (`POST`, `PUT`, `PATCH`, `DELETE`), request must include `X-CSRF-Token` matching `csrf_token` cookie.
- **Token Revocation**: Logged-out tokens are stored in `revoked_tokens`; `get_current_user` dependency immediately rejects revoked or expired tokens.
- **Immutable Auditing**: All authentication successes, failures, registrations, password changes, and admin user operations are recorded with IP, user-agent, and correlation ID.

---

## 7. Development Seed Accounts

Seed accounts are created ONLY when `APP_ENV` is `development` or `testing`, with passwords sourced from `SEED_ADMIN_PASSWORD`, `SEED_ASSESSOR_PASSWORD`, and `SEED_VIEWER_PASSWORD` (or randomly generated if omitted). For production, use `bootstrap_admin`.

| Role | Email | Password |
| :--- | :--- | :--- |
| Security Assessor | `jason.rivera@acmesecurity.io` | `<configured via SEED_ASSESSOR_PASSWORD>` |
| System Admin | `admin@reconshield.io` | `<configured via SEED_ADMIN_PASSWORD>` |
| Read-only Viewer | `viewer@acmesecurity.io` | `<configured via SEED_VIEWER_PASSWORD>` |

