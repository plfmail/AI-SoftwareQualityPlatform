@echo off
chcp 65001 >nul
echo ===============================================
echo   JMeter AI Platform - Docker 启动脚本
echo ===============================================
echo.

:: 检查 Docker 是否运行
docker info >nul 2>&1
if %ERRORLEVEL% neq 0 (
    echo [错误] Docker 未运行，请先启动 Docker Desktop
    pause
    exit /b 1
)

:: 复制 .env.docker 为 .env（如果还没有 .env）
if not exist ".env" (
    if exist ".env.docker" (
        echo [INFO] 检测到 .env.docker，正在复制为 .env...
        copy /Y ".env.docker" ".env"
    )
)

:: 启动所有服务
echo [INFO] 正在启动 MySQL / Backend / Frontend...
docker compose up -d --build

if %ERRORLEVEL% neq 0 (
    echo [错误] 启动失败！
    pause
    exit /b 1
)

echo.
echo ===============================================
echo   启动成功！服务访问地址：
echo ===============================================
echo   前端:   http://localhost:3000
echo   后端:   http://localhost:5000
echo   MySQL:  localhost:3306
echo ===============================================
echo.
echo 常用命令:
echo   docker compose logs -f       查看日志
echo   docker compose down          停止服务
echo   docker compose restart       重启服务
echo.
pause
