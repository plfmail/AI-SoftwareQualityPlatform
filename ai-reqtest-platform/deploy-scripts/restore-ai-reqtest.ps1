# ============================================
# ai-reqtest-platform 数据恢复脚本
# 从备份恢复到命名卷
# ============================================
param(
    [string]$Session,
    [switch]$Force,
    [string]$BackupDir = "$PSScriptRoot\..\backups",
    [string]$ComposeDir = "$PSScriptRoot\.."
)

$ErrorActionPreference = "Stop"
Set-Location $ComposeDir
$IMG = "docker.m.daocloud.io/mysql:8.0"

# ========== 0. 查找备份 ==========
$allSessions = Get-ChildItem $BackupDir -Directory -Filter "ai-reqtest_*" -ErrorAction SilentlyContinue |
    Sort-Object LastWriteTime -Descending

if (-not $allSessions -or $allSessions.Count -eq 0) {
    Write-Error "未找到备份: $BackupDir\ai-reqtest_*"
}

if ($Session) {
    $sessionPath = Join-Path $BackupDir $Session
    if (-not (Test-Path $sessionPath)) { $sessionPath = $Session }
    if (-not (Test-Path $sessionPath)) { Write-Error "不存在: $sessionPath" }
} else {
    Write-Host ""
    Write-Host "============================================" -ForegroundColor Cyan
    Write-Host "  可用备份" -ForegroundColor Cyan
    Write-Host "============================================" -ForegroundColor Cyan
    for ($i = 0; $i -lt $allSessions.Count; $i++) {
        $d = $allSessions[$i]
        $sz = [math]::Round(((Get-ChildItem $d -File | Measure-Object Length -Sum).Sum) / 1MB, 2)
        [string[]]$contents = Get-ChildItem $d -File | ForEach-Object { $_.Name }
        Write-Host "  [$($i+1)] $($d.Name)  |  ${sz}MB"
        Write-Host "        $($contents -join ', ')" -ForegroundColor DarkGray
    }
    Write-Host ""
    $choice = Read-Host "输入序号 (1-$($allSessions.Count)) 或 q 退出"
    if ($choice -eq 'q') { exit 0 }
    $idx = [int]$choice - 1
    if ($idx -lt 0 -or $idx -ge $allSessions.Count) { Write-Error "无效: $choice" }
    $sessionPath = $allSessions[$idx].FullName
}

$sessionName = Split-Path $sessionPath -Leaf
$total = [math]::Round(((Get-ChildItem $sessionPath -File | Measure-Object Length -Sum).Sum) / 1MB, 2)

# ========== 1. 确认 ==========
Write-Host ""
Write-Host "============================================" -ForegroundColor Yellow
Write-Host "  ⚠️  恢复将覆盖所有当前 ai-reqtest 数据！" -ForegroundColor Yellow
Write-Host "============================================" -ForegroundColor Yellow
Write-Host "  备份: $sessionPath ($total MB)" -ForegroundColor White

if (-not $Force) {
    $confirm = Read-Host "输入 YES 确认 (其他取消)"
    if ($confirm -ne "YES") { Write-Host "已取消"; exit 0 }
}

# ========== 2. 停服 ==========
Write-Host ""
Write-Host "[1/4] 停止全部服务..." -ForegroundColor Cyan
docker compose stop 2>$null
docker compose down 2>$null
Write-Host "  容器已停止" -ForegroundColor DarkGray

# ========== 3. 恢复卷快照 ==========
Write-Host "[2/4] 恢复卷快照..." -ForegroundColor Cyan

$volMap = @(
    @{File="mysql_data";       Vol="ai-reqtest-platform_mysql_data"},
    @{File="postgres_data";    Vol="ai-reqtest-platform_postgres_data"},
    @{File="redis_data";       Vol="ai-reqtest-platform_redis_data"},
    @{File="qdrant_data";      Vol="ai-reqtest-platform_qdrant_data"},
    @{File="django_media";     Vol="ai-reqtest-platform_django_media"},
    @{File="weixin_data";      Vol="ai-reqtest-platform_weixin_data"}
)

$restored = 0; $skipped = 0
foreach ($v in $volMap) {
    $tgz = Get-ChildItem $sessionPath -Filter "*$($v.File)*.tar.gz" -ErrorAction SilentlyContinue | Select-Object -First 1
    if (-not $tgz) { $skipped++; continue }

    $exists = docker volume ls --filter "name=$($v.Vol)" --format "{{.Name}}" 2>$null
    if (-not $exists) { docker volume create $v.Vol | Out-Null }

    Write-Host "  恢复 $($v.File) ..." -ForegroundColor DarkGray
    docker run --rm --entrypoint "" `
        -v "$($v.Vol):/data" `
        -v "${sessionPath}:/backup:ro" `
        $IMG tar xzf "/backup/$($tgz.Name)" -C /data

    if ($LASTEXITCODE -eq 0) {
        Write-Host "    ✓ $($v.File)" -ForegroundColor Green
        $restored++
    } else {
        Write-Host "    ✕ $($v.File) 失败" -ForegroundColor Red
    }
}

# ========== 4. 恢复数据库 dump ==========
Write-Host "[3/4] 恢复数据库..." -ForegroundColor Cyan

# MySQL
$mysqlDump = Get-ChildItem $sessionPath -Filter "mysql_portal_dump.sql" -ErrorAction SilentlyContinue | Select-Object -First 1
if ($mysqlDump) {
    docker compose up -d mysql
    $ready = $false
    for ($i = 0; $i -lt 30; $i++) {
        $chk = docker exec lifengtest_mysql mysqladmin ping -h localhost 2>$null
        if ($chk -match "alive") { $ready = $true; break }
        Start-Sleep -Seconds 2
    }
    if ($ready) {
        $mysqlPw = if ($env:MYSQL_ROOT_PASSWORD) { $env:MYSQL_ROOT_PASSWORD } else { "root123456" }
        docker cp $mysqlDump.FullName lifengtest_mysql:/tmp/restore_mysql.sql
        docker exec lifengtest_mysql sh -c "mysql -u root -p'$mysqlPw' < /tmp/restore_mysql.sql"
        docker exec lifengtest_mysql rm -f /tmp/restore_mysql.sql
        Write-Host "  ✓ MySQL dump 导入" -ForegroundColor Green
    } else {
        Write-Host "  ✕ MySQL 未就绪（卷快照已恢复）" -ForegroundColor Yellow
    }
}

# PostgreSQL
$pgDump = Get-ChildItem $sessionPath -Filter "postgres_django_dump.sql" -ErrorAction SilentlyContinue | Select-Object -First 1
if ($pgDump) {
    docker compose up -d postgres
    $ready = $false
    for ($i = 0; $i -lt 30; $i++) {
        $chk = docker exec lifengtest_postgres pg_isready -U postgres 2>$null
        if ($chk -match "accepting") { $ready = $true; break }
        Start-Sleep -Seconds 2
    }
    if ($ready) {
        docker cp $pgDump.FullName lifengtest_postgres:/tmp/restore_pg.sql
        docker exec lifengtest_postgres sh -c "psql -U postgres -f /tmp/restore_pg.sql"
        docker exec lifengtest_postgres rm -f /tmp/restore_pg.sql
        Write-Host "  ✓ PostgreSQL dump 导入" -ForegroundColor Green
    } else {
        Write-Host "  ✕ PostgreSQL 未就绪（卷快照已恢复）" -ForegroundColor Yellow
    }
}

# ========== 5. 重启全部 ==========
Write-Host "[4/4] 启动全部服务..." -ForegroundColor Cyan
docker compose up -d

Write-Host ""
Write-Host "============================================" -ForegroundColor Green
Write-Host "[OK] 恢复完成" -ForegroundColor Green
Write-Host "  卷恢复: $restored 成功, $skipped 跳过" -ForegroundColor White
Write-Host "  来源: $sessionName" -ForegroundColor White
Write-Host "  访问: http://localhost:3005 (前端)" -ForegroundColor White
Write-Host "============================================" -ForegroundColor Green
