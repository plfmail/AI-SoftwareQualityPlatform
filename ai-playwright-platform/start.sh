#!/bin/bash

echo "🚀 JMeter AI 智能测试平台启动脚本"
echo "=================================="

# 检查 Python
if ! command -v python &> /dev/null; then
    echo "❌ 未找到 Python，请先安装 Python 3.8+"
    exit 1
fi

# 检查 Node.js
if ! command -v node &> /dev/null; then
    echo "❌ 未找到 Node.js，请先安装 Node.js 18+"
    exit 1
fi

# 启动后端
echo "📦 正在启动后端服务..."
cd backend

# 创建虚拟环境（如果不存在）
if [ ! -d "venv" ]; then
    echo "📝 创建 Python 虚拟环境..."
    python -m venv venv
fi

# 激活虚拟环境
source venv/bin/activate

# 安装依赖
echo "📥 安装后端依赖..."
pip install -r requirements.txt

# 创建存储目录
mkdir -p storage/scripts storage/reports storage/data storage/logs

# 启动 Flask 服务（后台运行）
echo "🌐 启动 Flask 后端服务 (http://localhost:5000)..."
python app.py &
BACKEND_PID=$!

cd ..

# 等待后端启动
sleep 3

# 启动前端
echo "🎨 正在启动前端服务..."
cd frontend

# 安装依赖
echo "📥 安装前端依赖..."
npm install

# 启动开发服务器
echo "🌐 启动 React 前端服务 (http://localhost:3000)..."
npm run dev &
FRONTEND_PID=$!

echo ""
echo "✅ 服务启动成功！"
echo "=================================="
echo "🌐 前端地址: http://localhost:3000"
echo "🔧 后端地址: http://localhost:5000"
echo ""
echo "按 Ctrl+C 停止所有服务"

# 等待用户中断
trap "kill $BACKEND_PID $FRONTEND_PID; exit" INT
wait
