<#
.SYNOPSIS
    ReconShield Platform One-Click Local Launcher (PowerShell)
.DESCRIPTION
    Starts the full ReconShield cybersecurity platform on localhost:
    - PostgreSQL 16 Database
    - FastAPI Backend REST API
    - Assessment Engine Background Worker
    - Production Frontend (Nginx SPA)
    - Optional Controlled Target Lab Containers (-Lab)
.PARAMETER Lab
    Also start the 4 controlled lab target containers (misconfigured HTTP/HTTPS, legacy TCP, hardened control).
.PARAMETER Seed
    Run the development database seeder with synthetic demonstration records.
.PARAMETER Build
    Rebuild Docker container images before starting.
.PARAMETER Logs
    Follow live container logs after startup.
.PARAMETER Stop
    Gracefully stop all ReconShield containers while preserving database and audit volumes.
#>
[CmdletBinding()]
param(
    [switch]$Lab,
    [switch]$Seed,
    [switch]$Build,
    [switch]$Logs,
    [switch]$Stop
)

$ErrorActionPreference = "Stop"
$ProjectDir = $PSScriptRoot

Write-Host "======================================================================" -ForegroundColor Cyan
Write-Host "  ReconShield Platform Launcher — Localhost Startup & Verification" -ForegroundColor Cyan
Write-Host "======================================================================" -ForegroundColor Cyan
Write-Host "[*] Project Directory: $ProjectDir"

# -----------------------------------------------------------------------------
# 1. Environment Configuration Check (.env)
# -----------------------------------------------------------------------------
$envPath = Join-Path $ProjectDir ".env"
$envExamplePath = Join-Path $ProjectDir ".env.example"

if (-not (Test-Path $envPath)) {
    if (Test-Path $envExamplePath) {
        Write-Host "[*] .env file not found. Initializing from .env.example..." -ForegroundColor Yellow
        Copy-Item -Path $envExamplePath -Destination $envPath
        $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
        function New-LocalDevSecret([int]$len) {
            $b = New-Object byte[] $len
            $rng.GetBytes($b)
            return [Convert]::ToBase64String($b).Replace('+','A').Replace('/','B').Replace('=','C').Substring(0,$len)
        }
        $envContent = Get-Content -Raw $envPath
        $envContent = $envContent.Replace("<CHANGE_ME_GENERATE_MIN_32_RANDOM_CHARS>", (New-LocalDevSecret 48))
        $envContent = $envContent.Replace("<CHANGE_ME_STRONG_DB_PASSWORD>", (New-LocalDevSecret 24))
        $envContent = $envContent.Replace("<CHANGE_ME_DEV_ADMIN_PASSWORD>", ("Adm!" + (New-LocalDevSecret 12) + "9"))
        $envContent = $envContent.Replace("<CHANGE_ME_DEV_ASSESSOR_PASSWORD>", ("Asr!" + (New-LocalDevSecret 12) + "9"))
        $envContent = $envContent.Replace("<CHANGE_ME_DEV_VIEWER_PASSWORD>", ("Vwr!" + (New-LocalDevSecret 12) + "9"))
        Set-Content -NoNewline -Path $envPath -Value $envContent
        Write-Warning "Created .env with freshly generated local development secrets. Review .env before staging/production deployment."
    } else {
        Write-Warning "Neither .env nor .env.example found. Docker Compose will use default fallback configuration."
    }
}

# -----------------------------------------------------------------------------
# 2. Locate Working Docker Environment (Windows Native vs WSL)
# -----------------------------------------------------------------------------
$DockerEnv = $null
$IsWsl = $false

# Check Windows Native Docker first
try {
    $null = docker info 2>&1
    if ($LASTEXITCODE -eq 0) {
        $DockerEnv = "Windows"
        $IsWsl = $false
        Write-Host "[+] Using Docker on Windows (Native Docker Engine)" -ForegroundColor Green
    }
} catch {
    # Not running natively
}

# If Windows Docker is down, check if Docker Desktop is installed and can be started
if (-not $DockerEnv) {
    $desktopPaths = @(
        "$env:ProgramFiles\Docker\Docker\Docker Desktop.exe",
        "$env:LOCALAPPDATA\Programs\DockerDesktop\Docker Desktop.exe"
    )
    $desktopExe = $desktopPaths | Where-Object { Test-Path $_ } | Select-Object -First 1

    if ($desktopExe) {
        Write-Host "[*] Docker Desktop detected at '$desktopExe'. Checking daemon..." -ForegroundColor Yellow
        Start-Process -FilePath $desktopExe
        Write-Host "[*] Waiting up to 120 seconds for Docker daemon to become responsive..." -ForegroundColor Yellow
        $waitCount = 0
        while ($waitCount -lt 120) {
            Start-Sleep -Seconds 5
            try {
                $null = docker info 2>&1
                if ($LASTEXITCODE -eq 0) {
                    $DockerEnv = "Windows"
                    $IsWsl = $false
                    Write-Host "[+] Docker Desktop is now running on Windows." -ForegroundColor Green
                    break
                }
            } catch {}
            $waitCount += 5
        }
    }
}

# If still not ready, check WSL Docker
if (-not $DockerEnv) {
    try {
        $wslCheck = wsl --version 2>&1
        if ($LASTEXITCODE -eq 0) {
            # Test if docker inside WSL is active
            $null = wsl docker info 2>&1
            if ($LASTEXITCODE -ne 0) {
                Write-Host "[*] WSL Docker service not active. Starting WSL docker service..." -ForegroundColor Yellow
                wsl -u root service docker start 2>&1 | Out-Null
                Start-Sleep -Seconds 3
            }
            $null = wsl docker info 2>&1
            if ($LASTEXITCODE -eq 0) {
                $DockerEnv = "WSL"
                $IsWsl = $true
                Write-Host "[+] Using Docker inside WSL (Ubuntu Docker Engine)" -ForegroundColor Green
            }
        }
    } catch {}
}

if (-not $DockerEnv) {
    Write-Error "No operational Docker daemon found! Please start Docker Desktop or ensure Docker is running in WSL (wsl -u root service docker start)."
    exit 1
}

# -----------------------------------------------------------------------------
# Helper Functions for Docker Execution
# -----------------------------------------------------------------------------
function Invoke-ComposeCommand {
    param([string[]]$ArgsList)
    if ($IsWsl) {
        $wslArgs = @("--cd", $ProjectDir, "docker", "compose") + $ArgsList
        & wsl @wslArgs
    } else {
        & docker compose @ArgsList
    }
}

function Get-ContainerHealth {
    param([string]$ContainerName)
    $status = ""
    try {
        if ($IsWsl) {
            $status = (wsl docker inspect --format "{{.State.Health.Status}}" $ContainerName 2>$null)
        } else {
            $status = (docker inspect --format "{{.State.Health.Status}}" $ContainerName 2>$null)
        }
        if ($status) { $status = $status.Trim() }
    } catch {}
    return $status
}

function Get-ContainerRunning {
    param([string]$ContainerName)
    $running = $false
    try {
        if ($IsWsl) {
            $res = (wsl docker inspect --format "{{.State.Running}}" $ContainerName 2>$null)
        } else {
            $res = (docker inspect --format "{{.State.Running}}" $ContainerName 2>$null)
        }
        if ($res) { $running = ($res.Trim() -eq "true") }
    } catch {}
    return $running
}

# -----------------------------------------------------------------------------
# 3. Handle Stop Argument
# -----------------------------------------------------------------------------
if ($Stop) {
    Write-Host "[*] Stopping ReconShield containers (preserving database and report volumes)..." -ForegroundColor Yellow
    $stopArgs = @("-f", "docker-compose.yml", "-f", "docker-compose.lab.yml", "--profile", "lab", "down")
    Invoke-ComposeCommand -ArgsList $stopArgs
    if ($LASTEXITCODE -eq 0) {
        Write-Host "[+] All ReconShield services stopped cleanly." -ForegroundColor Green
    } else {
        Write-Warning "Docker compose down exited with code $LASTEXITCODE."
    }
    exit $LASTEXITCODE
}

# -----------------------------------------------------------------------------
# 4. Check If Services Are Already Running
# -----------------------------------------------------------------------------
$backendHealth = Get-ContainerHealth "reconshield-backend"
$workerHealth  = Get-ContainerHealth "reconshield-worker"
$frontendRun   = Get-ContainerRunning "reconshield-frontend"

$needsStart = $Build.IsPresent -or ($backendHealth -ne "healthy") -or ($workerHealth -ne "healthy") -or (-not $frontendRun)

if ($needsStart) {
    $composeFiles = @("-f", "docker-compose.yml")
    if ($Lab) {
        $composeFiles += @("-f", "docker-compose.lab.yml", "--profile", "lab")
        Write-Host "[*] Lab profile enabled: Controlled target lab containers will be launched." -ForegroundColor Cyan
    }

    $upArgs = $composeFiles + @("up", "-d")
    if ($Build) {
        $upArgs += "--build"
        Write-Host "[*] Rebuilding container images before startup..." -ForegroundColor Yellow
    }

    Write-Host "[*] Starting ReconShield stack with docker compose up -d..." -ForegroundColor Cyan
    Invoke-ComposeCommand -ArgsList $upArgs
    if ($LASTEXITCODE -ne 0) {
        Write-Error "Failed to start ReconShield containers via docker compose. Exit code: $LASTEXITCODE"
        exit $LASTEXITCODE
    }

    # -----------------------------------------------------------------------------
    # 5. Wait for Services to Become Healthy
    # -----------------------------------------------------------------------------
    Write-Host "[*] Waiting for PostgreSQL and Backend API healthchecks (timeout 60s)..." -ForegroundColor Cyan
    $waitSec = 0
    while ($waitSec -lt 60) {
        $bh = Get-ContainerHealth "reconshield-backend"
        if ($bh -eq "healthy") {
            Write-Host "[+] Backend API is healthy." -ForegroundColor Green
            break
        }
        Start-Sleep -Seconds 3
        $waitSec += 3
    }

    Write-Host "[*] Verifying Assessment Engine Worker heartbeat..." -ForegroundColor Cyan
    $waitSec = 0
    while ($waitSec -lt 45) {
        $wh = Get-ContainerHealth "reconshield-worker"
        if ($wh -eq "healthy") {
            Write-Host "[+] Assessment Engine Worker heartbeat verified (healthy)." -ForegroundColor Green
            break
        }
        Start-Sleep -Seconds 3
        $waitSec += 3
    }

    # -----------------------------------------------------------------------------
    # 6. Apply Alembic Migrations
    # -----------------------------------------------------------------------------
    Write-Host "[*] Verifying and applying Alembic migrations..." -ForegroundColor Cyan
    $migArgs = @("exec", "-T", "backend", "alembic", "-c", "backend/alembic.ini", "upgrade", "head")
    Invoke-ComposeCommand -ArgsList $migArgs
    if ($LASTEXITCODE -eq 0) {
        Write-Host "[+] Database migrations up to date." -ForegroundColor Green
    } else {
        Write-Warning "Alembic reported an issue or schema was verified on startup by lifespan handler."
    }
} else {
    Write-Host "[+] All core ReconShield services are already running and healthy. Skipping restart." -ForegroundColor Green
}

# -----------------------------------------------------------------------------
# 7. Optional Database Seeding
# -----------------------------------------------------------------------------
if ($Seed) {
    Write-Host "[*] Running development database seeder with demonstration records..." -ForegroundColor Cyan
    $seedArgs = @("exec", "-T", "backend", "python", "scripts/seed_dev.py", "--with-demo")
    Invoke-ComposeCommand -ArgsList $seedArgs
    if ($LASTEXITCODE -eq 0) {
        Write-Host "[+] Development accounts and demonstration records successfully seeded." -ForegroundColor Green
    } else {
        Write-Warning "Seed script returned exit code $LASTEXITCODE."
    }
}

# -----------------------------------------------------------------------------
# 8. Detect Best Host Endpoint (localhost vs WSL IP)
# -----------------------------------------------------------------------------
Write-Host "[*] Testing frontend connectivity from Windows..." -ForegroundColor Cyan
$targetHost = "localhost"
$connected = $false

for ($i = 0; $i -lt 10; $i++) {
    try {
        $res = curl.exe -s -o NUL -w "%{http_code}" "http://localhost:5173/"
        if ($res -match "^[23]\d\d$") {
            $targetHost = "localhost"
            $connected = $true
            break
        }
    } catch {}
    Start-Sleep -Seconds 1
}

if (-not $connected -and $IsWsl) {
    try {
        $wslIp = (wsl hostname -I).Trim().Split()[0]
        $res = curl.exe -s -o NUL -w "%{http_code}" "http://${wslIp}:5173/"
        if ($res -match "^[23]\d\d$") {
            $targetHost = $wslIp
            $connected = $true
            Write-Host "[*] Connected via WSL IP: $targetHost" -ForegroundColor Yellow
        }
    } catch {}
}

# -----------------------------------------------------------------------------
# 9. Display Final Endpoints and Launch Browser
# -----------------------------------------------------------------------------
$appUrl = "http://${targetHost}:5173"
$docsUrl = "http://${targetHost}:8000/docs"
$healthUrl = "http://${targetHost}:8000/api/health"

Write-Host ""
Write-Host "======================================================================" -ForegroundColor Green
Write-Host "  RECONSHIELD PLATFORM IS ONLINE" -ForegroundColor Green
Write-Host "======================================================================" -ForegroundColor Green
Write-Host "  Frontend Application:   $appUrl" -ForegroundColor White
Write-Host "  Interactive API Docs:   $docsUrl" -ForegroundColor White
Write-Host "  Backend Diagnostic:     $healthUrl" -ForegroundColor White

if ($Lab) {
    Write-Host ""
    Write-Host "  Controlled Target Lab Endpoints:" -ForegroundColor Cyan
    Write-Host "  - Misconfigured HTTP:   http://${targetHost}:8081"
    Write-Host "  - Misconfigured HTTPS:  https://${targetHost}:8443"
    Write-Host "  - Hardened Control:     http://${targetHost}:8082 / https://${targetHost}:8444"
    Write-Host "  - Legacy TCP Services:  Ports 2121 (FTP), 2222 (SSH), 2525 (SMTP)"
}

Write-Host ""
Write-Host "  Development Accounts:" -ForegroundColor Yellow
Write-Host "  - Configured via SEED_* variables in your local .env file"
Write-Host "    (or generated by: python scripts/seed_dev.py)."
Write-Host "======================================================================" -ForegroundColor Green
Write-Host ""

# Launch Browser
try {
    Start-Process $appUrl
} catch {
    Write-Warning "Could not automatically open browser. Please navigate to $appUrl manually."
}

# -----------------------------------------------------------------------------
# 10. Logs or Background Keep-Alive
# -----------------------------------------------------------------------------
if ($Logs) {
    Write-Host "[*] Following container logs (Ctrl+C to detach)..." -ForegroundColor Cyan
    $composeFiles = @("-f", "docker-compose.yml")
    if ($Lab) { $composeFiles += @("-f", "docker-compose.lab.yml", "--profile", "lab") }
    $logArgs = $composeFiles + @("logs", "-f")
    Invoke-ComposeCommand -ArgsList $logArgs
} else {
    Write-Host "ReconShield is running in the background." -ForegroundColor Green
    Write-Host "To safely stop services at any time, run:" -ForegroundColor Yellow
    Write-Host "    .\start-reconshield.ps1 -Stop   (or .\stop-reconshield.ps1)" -ForegroundColor White
}
