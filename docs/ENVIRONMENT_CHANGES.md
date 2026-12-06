# Environment Changes Outside the Repository

This document catalogs every configuration change, service modification, tool installation, and network adjustment performed outside the project repository directory during all development and verification passes.

For each item, this inventory details:
- **What was changed and why**
- **Commands used to verify the current state**
- **Exact undo / restoration commands** to return the host or WSL environment to its baseline.

---

## 1. WSL Ubuntu: Native PostgreSQL Service

### What Was Done
- A native PostgreSQL server package (`postgresql`, `postgresql-contrib`) was installed inside the default WSL Ubuntu instance via `apt-get install -y postgresql`.
- The native systemd/SysV service for PostgreSQL was stopped and disabled so that it would not bind to port `5432` on WSL localhost or conflict with Docker container port bindings:
  ```bash
  sudo systemctl stop postgresql
  sudo systemctl disable postgresql
  ```

### Verification Command (Current State)
Check service status in WSL:
```bash
wsl systemctl status postgresql
# or
wsl service postgresql status
```
*Expected current state*: `inactive (dead)` or `stopped`.

### Undo Commands (Restore Native PostgreSQL)
To re-enable and restart the native service:
```bash
wsl sudo systemctl enable postgresql
wsl sudo systemctl start postgresql
```
To completely remove the native PostgreSQL installation from WSL:
```bash
wsl sudo apt-get purge -y postgresql postgresql-contrib
wsl sudo apt-get autoremove -y
```

---

## 2. WSL Ubuntu: Docker Engine & Container Stack

### What Was Done
- The Docker Engine (`docker.io`, `docker-compose-v2` or `containerd`) was installed/used inside WSL Ubuntu to run the ReconShield multi-container environment:
  - `reconshield-postgres` (PostgreSQL 16 on port 5432)
  - `reconshield-backend` (FastAPI on port 8000)
  - `reconshield-frontend` (Nginx serving production Vite bundle on port 5173)
  - `reconshield-worker` (Async assessment pipeline worker)
  - Lab containers: `reconshield-lab-misconfigured-http` (8081), `reconshield-lab-misconfigured-https` (8443), `reconshield-lab-hardened-control` (8082, 8444), `reconshield-lab-legacy-tcp` (2121, 2222, 2525).

### Verification Command (Current State)
```bash
wsl docker ps --format "table {{.Names}}\t{{.Status}}\t{{.Ports}}"
```

### Undo Commands (Stop and Remove Containers / Docker)
To stop and remove all project containers and volumes:
```bash
wsl docker compose -f docker-compose.yml down -v
```
To stop the WSL Docker daemon:
```bash
wsl sudo systemctl stop docker
wsl sudo systemctl disable docker
```
To purge Docker packages from WSL:
```bash
wsl sudo apt-get purge -y docker.io containerd runc
wsl sudo apt-get autoremove -y
```

---

## 3. WSL Port-Bridge Scripts / Background Relays

### What Was Done
- During multi-network diagnostics, background relays (`socat` / Python loopback bridges) were briefly evaluated to route loopback traffic (`127.0.0.1`) to the WSL virtual ethernet adapter (`<WSL_ADAPTER_IP>`).
- No permanent background daemon or systemd unit was installed for port forwarding; any transient relays were terminated.

### Verification Command (Current State)
Verify no rogue `socat` or relay processes are listening in WSL:
```bash
wsl ps aux | grep -E "socat|port-bridge|portproxy"
```
*Expected current state*: Only the grep process itself appears.

### Undo Command
```bash
wsl pkill -f socat || true
```

---

## 4. Windows Host: Network Port-Proxy (`netsh interface portproxy`)

### What Was Done
- An attempt was made from non-elevated PowerShell to configure Windows host port-forwarding from `127.0.0.1:5432` to the WSL adapter IP (`<WSL_ADAPTER_IP>:5432`) using:
  ```powershell
  netsh interface portproxy add v4tov4 listenport=5432 listenaddress=127.0.0.1 connectport=5432 connectaddress=<WSL_ADAPTER_IP>
  ```
- **Result**: The command failed with `The requested operation requires elevation (Run as administrator)`. Consequently, **no persistent Windows host port-proxy rules were created or modified**.

### Verification Command (Current State)
Check current Windows portproxy rules in PowerShell:
```powershell
netsh interface portproxy show all
```
*Expected current state*: Empty table or contains only pre-existing user configurations.

### Undo Command
If any rule on port 5432 or 5173 was registered in an elevated terminal, delete it via:
```powershell
netsh interface portproxy delete v4tov4 listenport=5432 listenaddress=127.0.0.1
netsh interface portproxy delete v4tov4 listenport=5173 listenaddress=127.0.0.1
```

---

## 5. Windows Host: Docker Desktop / Docker CLI

### What Was Done
- Docker Desktop was launched on the Windows host to provide Docker socket connectivity and WSL2 backend integration.

### Verification Command (Current State)
```powershell
Get-Process -Name "Docker Desktop" -ErrorAction SilentlyContinue
```

### Undo Command
To quit Docker Desktop:
```powershell
Stop-Process -Name "Docker Desktop" -Force -ErrorAction SilentlyContinue
```

---

## 6. Python Environment: Installed Project Packages

### What Was Done
- The project Python virtual environment (`backend/.venv`) on the Windows host had dependencies installed via `pip install` during development and test execution.
- Key packages added/updated:
  - `pytest-xdist` (v3.8.0) – Multi-core parallel test runner for `pytest -n auto`.
  - `reportlab` (v4.5.1) – Hardened executive PDF generation engine.
  - `playwright` (v1.58.0) – Headless browser automation for UI verification and evidence capture.
  - `asyncpg` (v0.31.0) – Async PostgreSQL driver.
  - `psycopg2-binary` (v2.9.11) – Sync PostgreSQL driver for migrations and schema verification.
  - `ruff` (v0.17.5), `mypy` (v1.19.1), `bandit` (v1.9.3) – Static analysis and security scanning tools.

Full manifest of installed packages in `backend/.venv`:
```
alembic==1.18.4, amqp==5.3.1, annotated-doc==0.0.4, anyio==4.12.1, asyncpg==0.31.0,
bandit==1.9.3, bcrypt==5.0.0, billiard==4.2.4, celery==5.6.3, certifi==2026.1.15,
click==8.3.1, click-didyoumean==0.4.0, click-plugins==1.1.1.2, click-repl==0.4.0,
colorama==0.4.6, coverage==7.13.4, dnspython==2.8.0, email_validator==2.3.0,
execnet==2.1.2, fastapi==0.135.1, greenlet==3.3.2, h11==0.16.0, httpcore==1.0.9,
httpx==0.28.1, idna==3.11, iniconfig==2.1.0, kombu==5.6.3, Mako==1.3.11,
MarkupSafe==3.0.3, mypy==1.19.1, mypy_extensions==1.1.0, packaging==26.0,
pathspec==1.0.4, pbr==7.1.0, pillow==12.1.1, pip==26.0.1, playwright==1.58.0,
pluggy==1.6.0, prompt_toolkit==3.0.52, psycopg2-binary==2.9.11, pydantic==2.12.5,
pydantic_core==2.50.1, pydantic-settings==2.16.1, Pygments==2.21.0, PyJWT==2.15.1,
pyparsing==3.3.3, pytest==9.2.0, pytest-asyncio==1.5.0, pytest-cov==5.0.0,
pytest-xdist==3.8.0, python-dotenv==1.2.4, python-multipart==0.0.32, PyYAML==6.0.3,
reportlab==4.5.1, requests==2.34.2, rich==15.0.0, ruff==0.17.5, setuptools==84.2.1,
sortedcontainers==2.4.0, SQLAlchemy==2.1.6, starlette==1.9.0, stevedore==5.10.0,
tomli==2.5.0, tomli_w==1.2.0, types-PyYAML==6.0.12.20261113, types-reportlab==5.1.0.20261104,
typing_extensions==4.16.0, typing-inspection==0.4.4, tzdata==2026.5, urllib3==2.8.0,
uvicorn==0.54.0, watchfiles==1.3.0, websockets==17.3
```

### Verification Command (Current State)
```powershell
backend\.venv\Scripts\python.exe -m pip list
```

### Undo Command
To restore the environment to minimal base requirements, either reinstall from `requirements.txt` or recreate the virtual environment:
```powershell
Remove-Item -Recurse -Force backend\.venv
python -m venv backend\.venv
backend\.venv\Scripts\pip install -r backend\requirements.txt
```
