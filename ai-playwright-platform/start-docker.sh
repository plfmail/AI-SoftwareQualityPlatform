#!/bin/bash
# ============================================================
# JMeter AI Platform - Docker 启动脚本 (Linux/macOS)
# ============================================================

set -e

echo "============================================---"
echo "  JMeter AI Platform - Docker 启动脚本"
echo "============================================---"
echo ""

# 检查 Docker 是否运行
if ! docker info > /dev/null 2>&1; then
    echo "[错误] Docker 未运行，请先启动 Docker"
    exit 1
fi

# 复制 .env.docker 为 .env（如果还没有 .env）
if [ ! -f ".env" ]; then
    if [ -f ".env.docker" ]; then
        echo "[INFO] 检测到 .env.docker，正在复制为 .env..."
        cp .env.docker .env
    fi
fi

# 构建并启动所有服务
echo "[INFO] 正在构建镜像并启动 MySQL / Backend / Frontend..."
docker compose up -d --build

echo ""
echo "============================================---"
echo "  启动成功！服务访问地址："
echo "============================================---"
echo "  前端:   http://localhost:3000"
echo "  后端:   http://localhost:5000"
echo "  MySQL:  localhost:3306 (root/root123456)"
echo "============================================---"
echo ""
echo "常用命令:"
echo "  docker compose logs -f        查看日志"
echo "  docker compose logs -f mysql  查看 MySQL 日志"
echo "  docker compose logs -f backend 查看后端日志"
echo "  docker compose down           停止服务"
echo "  docker compose restart        重启服务"
echo "  docker compose down -v       停止并删除数据卷（重置数据库）"
echo ""
