<#
.SYNOPSIS
    Starts the mobile-tester-agent in Docker with host ADB server connectivity.
.DESCRIPTION
    1. Restarts the host ADB server in TCP-listening mode (port 5037)
    2. Builds & starts the Docker container
    3. Verifies ADB connectivity from within the container
    4. Opens the dashboard in the browser

    Press Ctrl+C to stop the container and restore ADB to USB-only mode.
#>

$ErrorActionPreference = "Stop"
$ContainerName = "mobile-tester-agent"
$ImageName = "mobile-tester-agent:latest"
$AdbPort = 5037

# ──────────────────────────────────────────────
# Banner
# ──────────────────────────────────────────────
Write-Host ""
Write-Host "================================================" -ForegroundColor Cyan
Write-Host "  mobile-tester-agent — Docker + Host ADB" -ForegroundColor Cyan
Write-Host "================================================" -ForegroundColor Cyan
Write-Host ""

# ──────────────────────────────────────────────
# 1. Prerequisites
# ──────────────────────────────────────────────
Write-Host "[1/5] Checking prerequisites..." -ForegroundColor Yellow

if (-not (Get-Command "docker" -ErrorAction SilentlyContinue)) {
    Write-Host "  ERROR: Docker is not installed or not in PATH." -ForegroundColor Red
    exit 1
}
$dockerInfo = docker info 2>&1
if ($LASTEXITCODE -ne 0) {
    Write-Host "  ERROR: Docker Desktop is not running. Start it first." -ForegroundColor Red
    exit 1
}
Write-Host "  Docker Desktop  running." -ForegroundColor Green

if (-not (Get-Command "adb" -ErrorAction SilentlyContinue)) {
    Write-Host "  ERROR: adb not found. Install Android Platform Tools first." -ForegroundColor Red
    Write-Host "  https://developer.android.com/tools/releases/platform-tools" -ForegroundColor DarkGray
    exit 1
}
Write-Host "  ADB found." -ForegroundColor Green

# ──────────────────────────────────────────────
# 2. Restart ADB server in TCP mode
# ──────────────────────────────────────────────
Write-Host ""
Write-Host "[2/5] Switching ADB to TCP mode (port $AdbPort)..." -ForegroundColor Yellow

Write-Host "  Killing existing ADB server..."
adb kill-server 2>&1 | Out-Null
Start-Sleep -Seconds 1

Write-Host "  Starting ADB server with TCP listener..."
# Start ADB server in background, listening on all interfaces
$adbJob = Start-Job -ScriptBlock {
    param($port)
    adb -a -P $port nodaemon server 2>&1
} -ArgumentList $AdbPort

Start-Sleep -Seconds 2

# Verify the server is listening
$adbReady = $false
for ($i = 0; $i -lt 10; $i++) {
    $devices = adb -P $AdbPort devices 2>&1
    if ($LASTEXITCODE -eq 0 -and $devices -match "device") {
        $adbReady = $true
        break
    }
    Start-Sleep -Seconds 1
}

if (-not $adbReady) {
    Write-Host "  WARNING: ADB server started but no devices detected." -ForegroundColor Yellow
} else {
    Write-Host "  ADB server ready and listening on TCP :$AdbPort" -ForegroundColor Green
}

# Show connected devices
Write-Host ""
Write-Host "  Connected devices:" -ForegroundColor DarkGray
$deviceOutput = adb -P $AdbPort devices 2>&1
Write-Host ($deviceOutput -replace '^', '    ') -ForegroundColor DarkGray

# ──────────────────────────────────────────────
# 3. Verify .env exists
# ──────────────────────────────────────────────
Write-Host ""
Write-Host "[3/5] Verifying configuration..." -ForegroundColor Yellow

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$envFile = Join-Path $scriptDir ".env"
if (-not (Test-Path $envFile)) {
    Write-Host "  WARNING: .env not found. Copying from .env.example..." -ForegroundColor Yellow
    Copy-Item (Join-Path $scriptDir ".env.example") $envFile
    Write-Host "  Please edit .env and add your LLM API key(s), then re-run this script." -ForegroundColor Yellow
    Write-Host "  File: $envFile" -ForegroundColor Yellow
    Stop-Job $adbJob -ErrorAction SilentlyContinue
    exit 1
}
Write-Host "  .env found." -ForegroundColor Green

# ──────────────────────────────────────────────
# 4. Build & start container
# ──────────────────────────────────────────────
Write-Host ""
Write-Host "[4/5] Building & starting Docker container..." -ForegroundColor Yellow

Push-Location $scriptDir

# Stop existing container if any
docker stop $ContainerName 2>&1 | Out-Null
docker rm $ContainerName 2>&1 | Out-Null

# Build
Write-Host "  Building image (this may take a few minutes on first run)..."
docker compose build

# Start
Write-Host "  Starting container..."
docker compose up -d

Pop-Location

# Wait for backend
Write-Host "  Waiting for backend to accept connections..."
$ready = $false
for ($i = 0; $i -lt 30; $i++) {
    try {
        $null = Invoke-WebRequest -Uri "http://localhost:8080/report" -TimeoutSec 2 -ErrorAction SilentlyContinue
        $ready = $true
        break
    } catch { }
    Start-Sleep -Seconds 1
}

if (-not $ready) {
    Write-Host "  WARNING: Backend did not become ready within 30s. Check logs:" -ForegroundColor Yellow
    Write-Host "    docker logs $ContainerName" -ForegroundColor DarkGray
} else {
    Write-Host "  Backend ready on http://localhost:8080" -ForegroundColor Green
}

# ──────────────────────────────────────────────
# 5. Verify ADB connectivity from container
# ──────────────────────────────────────────────
Write-Host ""
Write-Host "[5/5] Verifying container ADB connectivity..." -ForegroundColor Yellow

$adbCheck = docker exec $ContainerName adb devices 2>&1
if ($LASTEXITCODE -eq 0 -and $adbCheck -match "device") {
    Write-Host "  Container can see host devices!" -ForegroundColor Green
    Write-Host ($adbCheck -replace '^', '    ')
} else {
    Write-Host "  WARNING: Container cannot reach host ADB server." -ForegroundColor Yellow
    Write-Host "  Raw output: $adbCheck" -ForegroundColor DarkGray
    Write-Host "  Troubleshooting:" -ForegroundColor DarkGray
    Write-Host "    1. Is Windows Firewall blocking port $AdbPort?" -ForegroundColor DarkGray
    Write-Host "    2. Run: netsh advfirewall firewall add rule name='ADB' dir=in action=allow protocol=TCP localport=$AdbPort" -ForegroundColor DarkGray
}

# ──────────────────────────────────────────────
# Done
# ──────────────────────────────────────────────
Write-Host ""
Write-Host "================================================" -ForegroundColor Cyan
Write-Host "  Dashboard : http://localhost:5173" -ForegroundColor White
Write-Host "  API       : http://localhost:8080" -ForegroundColor White
Write-Host "  Artifacts : $(Join-Path $scriptDir 'output\')" -ForegroundColor White
Write-Host "================================================" -ForegroundColor Cyan
Write-Host ""

# Open browser
Start-Process "http://localhost:5173"

# ──────────────────────────────────────────────
# Cleanup on Ctrl+C
# ──────────────────────────────────────────────
$cleanup = {
    Write-Host ""
    Write-Host "Shutting down..." -ForegroundColor Yellow
    
    Write-Host "  Stopping container..."
    Push-Location $scriptDir
    docker compose down 2>&1 | Out-Null
    Pop-Location
    
    Write-Host "  Stopping ADB server..."
    Stop-Job $adbJob -ErrorAction SilentlyContinue
    Remove-Job $adbJob -ErrorAction SilentlyContinue
    adb kill-server 2>&1 | Out-Null
    
    Write-Host "  Done. Restart Docker Desktop if you need normal ADB connectivity." -ForegroundColor Green
}
try {
    Write-Host "Press Ctrl+C to stop all services." -ForegroundColor DarkGray
    # Block and wait — user exits with Ctrl+C
    while ($true) { Start-Sleep -Seconds 1 }
} finally {
    & $cleanup
}
