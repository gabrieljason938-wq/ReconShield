@echo off
setlocal EnableDelayedExpansion

REM -----------------------------------------------------------------------------
REM ReconShield Platform Launcher
REM 1. Navigate to script's directory with spaces quoted safely
REM -----------------------------------------------------------------------------
cd /d "%~dp0"
set "PROJ_DIR=%~dp0"
if "%PROJ_DIR:~-1%"=="\" set "PROJ_DIR=%PROJ_DIR:~0,-1%"

REM -----------------------------------------------------------------------------
REM 2. Ensure .env exists; copy from .env.example if missing
REM -----------------------------------------------------------------------------
if exist ".env" goto :env_checked
if not exist ".env.example" (
    echo [WARN] Neither .env nor .env.example found. Docker Compose will use default environment variables.
    goto :env_checked
)
echo [*] .env not found. Creating .env from .env.example...
copy ".env.example" ".env" >nul
powershell -NoProfile -Command "$p = '.env'; $c = Get-Content -Raw $p; $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create(); function New-Rand($len){ $b = New-Object byte[] $len; $rng.GetBytes($b); [Convert]::ToBase64String($b).Replace('+','A').Replace('/','B').Replace('=','C').Substring(0,$len) }; $c = $c.Replace('<CHANGE_ME_GENERATE_MIN_32_RANDOM_CHARS>', (New-Rand 48)).Replace('<CHANGE_ME_STRONG_DB_PASSWORD>', (New-Rand 24)).Replace('<CHANGE_ME_DEV_ADMIN_PASSWORD>', ('Adm!' + (New-Rand 12) + '9')).Replace('<CHANGE_ME_DEV_ASSESSOR_PASSWORD>', ('Asr!' + (New-Rand 12) + '9')).Replace('<CHANGE_ME_DEV_VIEWER_PASSWORD>', ('Vwr!' + (New-Rand 12) + '9')); Set-Content -NoNewline -Path $p -Value $c" >nul 2>&1
echo [WARN] Created .env with freshly generated local development secrets. Review .env before staging/production use.

:env_checked

REM -----------------------------------------------------------------------------
REM 3. Parse CLI Arguments (combinable, case-insensitive)
REM -----------------------------------------------------------------------------
set "ARG_LAB=0"
set "ARG_SEED=0"
set "ARG_BUILD=0"
set "ARG_LOGS=0"
set "ARG_STOP=0"

for %%A in (%*) do (
    set "PARAM=%%~A"
    if /i "!PARAM!"=="lab"   set "ARG_LAB=1"
    if /i "!PARAM!"=="seed"  set "ARG_SEED=1"
    if /i "!PARAM!"=="build" set "ARG_BUILD=1"
    if /i "!PARAM!"=="logs"  set "ARG_LOGS=1"
    if /i "!PARAM!"=="stop"  set "ARG_STOP=1"
)

REM -----------------------------------------------------------------------------
REM 4. Locate working Docker daemon (Windows native first, then WSL)
REM -----------------------------------------------------------------------------
set "IS_WSL=0"

REM Test Windows Docker first
docker info >nul 2>&1
if !errorlevel! equ 0 (
    set "IS_WSL=0"
    echo [+] Using Docker on Windows [Native Docker Engine]
    goto :docker_ready
)

REM If Windows docker daemon is down, check if Docker Desktop is installed and launch it
set "DOCKER_DESKTOP_EXE="
if exist "%ProgramFiles%\Docker\Docker\Docker Desktop.exe" (
    set "DOCKER_DESKTOP_EXE=%ProgramFiles%\Docker\Docker\Docker Desktop.exe"
) else if exist "%LOCALAPPDATA%\Programs\DockerDesktop\Docker Desktop.exe" (
    set "DOCKER_DESKTOP_EXE=%LOCALAPPDATA%\Programs\DockerDesktop\Docker Desktop.exe"
)

if not defined DOCKER_DESKTOP_EXE goto :check_wsl_docker

echo [*] Docker Desktop detected at "%DOCKER_DESKTOP_EXE%". Starting daemon...
start "" "%DOCKER_DESKTOP_EXE%"
echo [*] Waiting up to 120 seconds for Docker Desktop daemon to start...
set /a DESKTOP_WAIT=0

:wait_desktop_loop
ping 127.0.0.1 -n 6 >nul
docker info >nul 2>&1
if !errorlevel! equ 0 (
    set "IS_WSL=0"
    echo [+] Docker Desktop is now running on Windows.
    goto :docker_ready
)
set /a DESKTOP_WAIT+=5
if !DESKTOP_WAIT! lss 120 goto :wait_desktop_loop
echo [WARN] Windows Docker Desktop daemon did not become ready in 120s. Checking WSL...

:check_wsl_docker
wsl --version >nul 2>&1
if !errorlevel! neq 0 goto :no_docker_found

wsl docker info >nul 2>&1
if !errorlevel! neq 0 (
    echo [*] WSL Docker service not active. Starting WSL Docker service...
    wsl -u root service docker start >nul 2>&1
    ping 127.0.0.1 -n 4 >nul
)

wsl docker info >nul 2>&1
if !errorlevel! equ 0 (
    set "IS_WSL=1"
    echo [+] Using Docker inside WSL [Ubuntu Docker Engine]
    goto :docker_ready
)

:no_docker_found
echo.
echo [-] ERROR: No operational Docker daemon could be found!
echo [WARN] Please ensure either Docker Desktop or WSL Docker Engine is installed and running.
echo [WARN] If using WSL, you can start the service manually: wsl -u root service docker start
exit /b 1

:docker_ready

REM -----------------------------------------------------------------------------
REM 5. Handle "stop" argument
REM -----------------------------------------------------------------------------
if "!ARG_STOP!"=="1" (
    echo [*] Stopping all ReconShield containers [preserving database and audit volumes]...
    call :run_compose -f docker-compose.yml -f docker-compose.lab.yml --profile lab down
    echo [+] All ReconShield services stopped successfully.
    exit /b 0
)

REM -----------------------------------------------------------------------------
REM 6. Configure Compose Files and Build Flags
REM -----------------------------------------------------------------------------
if "!ARG_LAB!"=="1" (
    set "COMPOSE_FILES=-f docker-compose.yml -f docker-compose.lab.yml --profile lab"
    echo [*] Lab profile enabled: Controlled target lab containers will be started.
) else (
    set "COMPOSE_FILES=-f docker-compose.yml"
)

if "!ARG_BUILD!"=="1" (
    set "UP_FLAGS=--build"
    echo [*] Build flag passed: Rebuilding container images before startup...
) else (
    set "UP_FLAGS="
)

REM -----------------------------------------------------------------------------
REM 7. Start Services (PostgreSQL, Backend API, Worker, Frontend)
REM -----------------------------------------------------------------------------
echo [*] Starting ReconShield platform services with docker compose up -d...
call :run_compose !COMPOSE_FILES! up -d !UP_FLAGS!
if !errorlevel! neq 0 (
    echo [-] ERROR: Failed to start containers via docker compose.
    exit /b 1
)

REM -----------------------------------------------------------------------------
REM 8. Wait for Backend and Worker to become healthy
REM -----------------------------------------------------------------------------
echo [*] Waiting for PostgreSQL and Backend API to report healthy [timeout 60s]...
set /a HEALTH_WAIT=0
:wait_backend_health
call :get_health reconshield-backend BACKEND_STATUS
if "!BACKEND_STATUS!"=="healthy" (
    echo [+] Backend API container is healthy.
    goto :wait_worker_health_start
)
if "!BACKEND_STATUS!"=="unhealthy" (
    echo [WARN] Backend container reported unhealthy state.
    goto :run_migrations
)
ping 127.0.0.1 -n 4 >nul
set /a HEALTH_WAIT+=3
if !HEALTH_WAIT! lss 60 goto :wait_backend_health
echo [WARN] Timed out waiting for Backend API healthcheck. Continuing...

:wait_worker_health_start
echo [*] Checking ReconShield Assessment Engine Worker status...
set /a WORKER_WAIT=0
:wait_worker_health
call :get_health reconshield-worker WORKER_STATUS
if "!WORKER_STATUS!"=="healthy" (
    echo [+] Assessment Engine Worker heartbeat verified [healthy].
    goto :run_migrations
)
if "!WORKER_STATUS!"=="unhealthy" (
    echo [WARN] Worker container reported unhealthy state.
    goto :run_migrations
)
ping 127.0.0.1 -n 4 >nul
set /a WORKER_WAIT+=3
if !WORKER_WAIT! lss 45 goto :wait_worker_health
echo [WARN] Worker heartbeat took longer than 45s. Continuing...

REM -----------------------------------------------------------------------------
REM 9. Apply Alembic Migrations and Optional Seed
REM -----------------------------------------------------------------------------
:run_migrations
echo [*] Verifying and applying Alembic database migrations...
call :run_compose exec -T backend alembic -c backend/alembic.ini upgrade head
if !errorlevel! neq 0 (
    echo [WARN] Alembic migration reported an error or schema was already verified by backend entrypoint.
) else (
    echo [+] Database schema verified and up to date.
)

if "!ARG_SEED!"=="1" (
    echo [*] Running development database seeder with demonstration records...
    call :run_compose exec -T backend python scripts/seed_dev.py --with-demo
    if !errorlevel! neq 0 (
        echo [WARN] Database seeding script returned non-zero code.
    ) else (
        echo [+] Database seeded successfully with demo records.
    )
)

REM -----------------------------------------------------------------------------
REM 10. Check Frontend Responsiveness from Windows
REM -----------------------------------------------------------------------------
echo [*] Verifying Frontend connectivity from Windows [curl.exe]...
set "HOST_TARGET=localhost"
set "FRONTEND_RESPONDED=0"
set /a CURL_WAIT=0

:check_curl_loop
curl.exe -s -o nul -w "%%{http_code}" http://localhost:5173/ | findstr /r "^2.. ^3.." >nul 2>&1
if !errorlevel! equ 0 (
    set "HOST_TARGET=localhost"
    set "FRONTEND_RESPONDED=1"
    goto :display_urls
)

ping 127.0.0.1 -n 3 >nul
set /a CURL_WAIT+=2
if !CURL_WAIT! lss 20 goto :check_curl_loop

REM If localhost was not reachable from Windows and Docker is running in WSL, test WSL IP
if "!IS_WSL!"=="1" (
    for /f "tokens=1" %%I in ('wsl hostname -I 2^>nul') do (
        set "CANDIDATE_IP=%%I"
        curl.exe -s -o nul -w "%%{http_code}" http://!CANDIDATE_IP!:5173/ | findstr /r "^2.. ^3.." >nul 2>&1
        if !errorlevel! equ 0 (
            set "HOST_TARGET=!CANDIDATE_IP!"
            set "FRONTEND_RESPONDED=1"
            echo [*] Detected WSL IP reachable from Windows: !HOST_TARGET!
            goto :display_urls
        )
    )
)

:display_urls
echo.
echo ======================================================================
echo    ReconShield Platform is Ready!
echo ======================================================================
echo    Frontend Application:   http://!HOST_TARGET!:5173
echo    Backend API Docs:       http://!HOST_TARGET!:8000/docs
echo    Backend Health:         http://!HOST_TARGET!:8000/api/health
if not "!ARG_LAB!"=="1" goto :skip_lab_urls
echo.
echo    Controlled Test Lab Targets:
echo    - Misconfigured HTTP:   http://!HOST_TARGET!:8081
echo    - Misconfigured HTTPS:  https://!HOST_TARGET!:8443
echo    - Hardened Control:     http://!HOST_TARGET!:8082 / https://!HOST_TARGET!:8444
echo    - Legacy TCP Services:  FTP 2121, SSH 2222, SMTP 2525
:skip_lab_urls
echo.
echo    Development Accounts:
echo    - Credentials are configured via SEED_* variables in your local .env file
echo      [or generated by: scripts\seed_dev.py].
echo ======================================================================

REM Launch in default browser
start "" "http://!HOST_TARGET!:5173"

REM If logs argument passed, follow logs
if "!ARG_LOGS!"=="1" (
    echo [*] Attaching to container logs [Press Ctrl+C to detach]...
    call :run_compose !COMPOSE_FILES! logs -f
) else (
    echo.
    echo ReconShield services are running in the background.
    echo Press any key to close this launcher window [containers will keep running].
    echo To stop services at any time, run: stop.bat
    pause >nul
)

exit /b 0

REM =============================================================================
REM Helper Subroutines
REM =============================================================================
:run_compose
if "!IS_WSL!"=="1" (
    wsl --cd "%PROJ_DIR%" docker compose %*
) else (
    docker compose %*
)
exit /b %errorlevel%

:get_health
set "%~2="
if "!IS_WSL!"=="1" (
    for /f "delims=" %%S in ('wsl docker inspect --format "{{.State.Health.Status}}" %~1 2^>nul') do set "%~2=%%S"
) else (
    for /f "delims=" %%S in ('docker inspect --format "{{.State.Health.Status}}" %~1 2^>nul') do set "%~2=%%S"
)
exit /b 0
