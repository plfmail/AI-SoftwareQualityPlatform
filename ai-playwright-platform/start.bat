@echo off
chcp 65001
echo 🚀 JMeter AI 智能测试平台启动脚本
echo ==================================

REM 检查 Python
python --version >nul 2>&1
if errorlevel 1 (
    echo ❌ 未找到 Python，请先安装 Python 3.8+
    exit /b 1
)

REM 检查 Node.js
node --version >nul 2>&1
if errorlevel 1 (
    echo ❌ 未找到 Node.js，请先安装 Node.js 18+
    exit /b 1
)

REM 启动后端
echo 📦 正在启动后端服务...
cd backend

REM 创建虚拟环境（如果不存在）
if not exist "venv" (
    echo 📝 创建 Python 虚拟环境...
    python -m venv venv
)

REM 激活虚拟环境
call venv\Scripts\activate.bat

REM 安装依赖
echo 📥 安装后端依赖...
pip install -r requirements.txt

REM 创建存储目录
if not exist "storage\scripts" mkdir storage\scripts
if not exist "storage\reports" mkdir storage\reports
if not exist "storage\data" mkdir storage\data
if not exist "storage\logs" mkdir storage\logs

REM 启动 Flask 服务（新窗口）
echo 🌐 启动 Flask 后端服务 (http://localhost:5000)...
start "JMeter AI Backend" cmd /k "python app.py"

cd ..

REM 等待后端启动
timeout /t 3 /nobreak >nul

REM 启动前端
echo 🎨 正在启动前端服务...
cd frontend

REM 安装依赖
echo 📥 安装前端依赖...
call npm install

REM 启动开发服务器
echo 🌐 启动 React 前端服务 (http://localhost:3000)...
start "JMeter AI Frontend" cmd /k "npm run dev"

cd ..

echo.
echo ✅ 服务启动成功！
echo ==================================
echo 🌐 前端地址: http://localhost:3000
echo 🔧 后端地址: http://localhost:5000
echo.
pause
