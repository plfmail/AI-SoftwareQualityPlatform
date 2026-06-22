# ============================================
# ai-reqtest-platform 数据备份脚本
# 备份: MySQL dump + PostgreSQL dump + 6 卷快照
# ============================================
param(
    [int]$KeepCopies = 1,
    [string]$BackupDir = "$PSScriptRoot\..\backups",
    [string]$ComposeDir = "$PSScriptRoot\.."
)

$ErrorActionPreference = "Stop"
Set-Location $ComposeDir
$IMG = "docker.m.daocloud.io/mysql:8.0"

# ========== 0. 准备 ==========
New-Item -ItemType Directory -Force -Path $BackupDir | Out-Null
$ts = Get-Date -Format "yyyyMMdd_HHmm"
$sessionDir = Join-Path $BackupDir "ai-reqtest_${ts}"
New-Item -ItemType Directory -Force -Path $sessionDir | Out-Null

Write-Host "============================================" -ForegroundColor Cyan
Write-Host "  ai-reqtest-platform 数据备份" -ForegroundColor Cyan
Write-Host "  时间: $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')" -ForegroundColor DarkGray
Write-Host "  目标: $sessionDir" -ForegroundColor DarkGray
Write-Host "============================================" -ForegroundColor Cyan

# ========== 1. MySQL dump (Portal 认证库) ==========
Write-Host ""
Write-Host "[1/3] MySQL 一致性备份 (mysqldump)..." -ForegroundColor Yellow
$mysqlOK = $false
$mysqlBackup = Join-Path $sessionDir "mysql_portal_dump.sql"

try {
    $mysqlPw = if ($env:MYSQL_ROOT_PASSWORD) { $env:MYSQL_ROOT_PASSWORD } else { "root123456" }
    $result = docker exec lifengtest_mysql sh -c "mysqldump -u root -p'$mysqlPw' --all-databases --single-transaction --routines --triggers --events" 2>$null | Out-String
    if ($LASTEXITCODE -eq 0 -and $result.Length -gt 256) {
        $result | Out-File -FilePath $mysqlBackup -Encoding UTF8
        $sz = [math]::Round((Get-Item $mysqlBackup).Length / 1MB, 2)
        Write-Host "  ✓ mysqldump: mysql_portal_dump.sql (${sz}MB)" -ForegroundColor Green
        $mysqlOK = $true
    } else {
        throw "mysqldump 返回异常"
    }
}
catch {
    Write-Host "  ✕ mysqldump 失败 (容器可能未运行): $_" -ForegroundColor Yellow
    Write-Host "  卷快照已覆盖 /var/lib/mysql" -ForegroundColor DarkGray
}

# ========== 2. PostgreSQL dump (Django 业务库) ==========
Write-Host ""
Write-Host "[2/3] PostgreSQL 一致性备份 (pg_dumpall)..." -ForegroundColor Yellow
$pgOK = $false
$pgBackup = Join-Path $sessionDir "postgres_django_dump.sql"

try {
    $pgUser = if ($env:POSTGRES_USER) { $env:POSTGRES_USER } else { "postgres" }
    $result = docker exec lifengtest_postgres sh -c "pg_dumpall -U $pgUser -c --if-exists" 2>$null | Out-String
    if ($LASTEXITCODE -eq 0 -and $result.Length -gt 256) {
        $result | Out-File -FilePath $pgBackup -Encoding UTF8
        $sz = [math]::Round((Get-Item $pgBackup).Length / 1MB, 2)
        Write-Host "  ✓ pg_dumpall: postgres_django_dump.sql (${sz}MB)" -ForegroundColor Green
        $pgOK = $true
    } else {
        throw "pg_dumpall 返回异常"
    }
}
catch {
    Write-Host "  ✕ pg_dumpall 失败 (容器可能未运行): $_" -ForegroundColor Yellow
    Write-Host "  卷快照已覆盖 /var/lib/postgresql/data" -ForegroundColor DarkGray
}

# ========== 3. 卷快照 ==========
Write-Host ""
Write-Host "[3/3] 卷快照备份..." -ForegroundColor Yellow

$volumes = @(
    @{Name="ai-reqtest-platform_mysql_data";      Short="mysql_data";      Desc="MySQL Portal 认证库"},
    @{Name="ai-reqtest-platform_postgres_data";    Short="postgres_data";   Desc="PostgreSQL Django 业务库"},
    @{Name="ai-reqtest-platform_redis_data";       Short="redis_data";      Desc="Redis AOF 缓存"},
    @{Name="ai-reqtest-platform_qdrant_data";      Short="qdrant_data";     Desc="Qdrant 向量数据库"},
    @{Name="ai-reqtest-platform_django_media";     Short="django_media";    Desc="Django 媒体文件"},
    @{Name="ai-reqtest-platform_weixin_data";      Short="weixin_data";     Desc="微信插件数据"}
)

$vOK = 0; $vFail = 0
foreach ($v in $volumes) {
    $exists = docker volume ls --filter "name=$($v.Name)" --format "{{.Name}}" 2>$null
    if (-not $exists) { Write-Host "  - $($v.Short) (卷未创建，跳过)" -ForegroundColor DarkGray; continue }

    docker run --rm --entrypoint "" `
        -v "$($v.Name):/data:ro" `
        -v "${sessionDir}:/backup" `
        $IMG tar czf "/backup/$($ts)_$($v.Short).tar.gz" `
            --exclude='*.sock' --exclude='*.pid' --exclude='*.lock' `
            -C /data . 2>&1 | Out-Null

    $tgz = Get-ChildItem $sessionDir -Filter "*$($v.Short).tar.gz" -ErrorAction SilentlyContinue |
        Sort-Object LastWriteTime -Descending | Select-Object -First 1

    if ($tgz) {
        $sz = [math]::Round($tgz.Length / 1MB, 2)
        Write-Host "  ✓ $($v.Short) ($($v.Desc)): $sz MB" -ForegroundColor Green
        $vOK++
    } else {
        Write-Host "  ✕ $($v.Short) 失败" -ForegroundColor Red
        $vFail++
    }
}

# ========== 汇总 ==========
$total = [math]::Round(((Get-ChildItem $sessionDir -File | Measure-Object Length -Sum).Sum) / 1MB, 2)

Write-Host ""
Write-Host "============================================" -ForegroundColor Green
Write-Host "[OK] 备份完成" -ForegroundColor Green
Write-Host "  卷快照: $vOK 成功, $vFail 失败" -ForegroundColor White
Write-Host "  MySQL dump: $(if($mysqlOK){'成功'}else{'失败/跳过'})" -ForegroundColor White
Write-Host "  PostgreSQL dump: $(if($pgOK){'成功'}else{'失败/跳过'})" -ForegroundColor White
Write-Host "  总大小: ${total} MB" -ForegroundColor White
Write-Host "  路径: $sessionDir" -ForegroundColor White
Write-Host "============================================" -ForegroundColor Green

# ========== 轮转 ==========
$allSessions = Get-ChildItem $BackupDir -Directory -Filter "ai-reqtest_*" |
    Sort-Object LastWriteTime -Descending
if ($allSessions.Count -gt $KeepCopies) {
    $allSessions | Select-Object -Skip $KeepCopies | Remove-Item -Recurse -Force
}
Write-Host "  保留 $KeepCopies 份, 当前 $($allSessions.Count) 份" -ForegroundColor DarkGray
