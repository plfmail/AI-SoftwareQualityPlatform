# ============================================================
# Playwright AI Platform - Backend (Flask + Flask-SocketIO)
# ============================================================

FROM docker.m.daocloud.io/python:3.11-slim

# 防止 Python 缓冲输出
ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1

WORKDIR /app

# 安装基础依赖（使用阿里云 apt 镜像），先用默认源装 keyring 再配镜像源
RUN rm -f /etc/apt/sources.list.d/*.sources && \
    apt-get update --fix-missing && apt-get install -y debian-archive-keyring && \
    echo 'deb http://deb.debian.org/debian/ trixie main non-free-firmware' > /etc/apt/sources.list && \
    echo 'deb http://deb.debian.org/debian/ trixie-updates main non-free-firmware' >> /etc/apt/sources.list && \
    echo 'deb http://security.debian.org/debian-security trixie-security main' >> /etc/apt/sources.list && \
    apt-get update --fix-missing && apt-get install -y --no-install-recommends \
    default-mysql-client \
    curl \
    ca-certificates \
    xz-utils \
    libglib2.0-0 libnss3 libnspr4 libdbus-1-3 libatk1.0-0t64 libatk-bridge2.0-0t64 \
    libcups2t64 libdrm2 libxcb1 libxkbcommon0 libx11-6 libxcomposite1 libxdamage1 \
    libxext6 libxfixes3 libxrandr2 libgbm1 libpango-1.0-0 libcairo2 libasound2t64 \
    libatspi2.0-0t64 \
    && rm -rf /var/lib/apt/lists/*

# 安装 Node.js 20 LTS（使用国内 npmmirror 镜像下载二进制）
RUN curl -fsSL https://cdn.npmmirror.com/binaries/node/v20.18.0/node-v20.18.0-linux-x64.tar.xz -o /tmp/node.tar.xz && \
    tar -xJf /tmp/node.tar.xz -C /usr/local --strip-components=1 && \
    rm /tmp/node.tar.xz && \
    npm config set registry https://registry.npmmirror.com

# 复制依赖文件
COPY requirements.txt .

# 安装 Python 依赖
RUN pip config set global.index-url https://mirrors.aliyun.com/pypi/simple/ && pip install --no-cache-dir --default-timeout=120 --retries 5 -r requirements.txt

# 安装 Playwright 浏览器（chromium）（使用国内镜像）
ENV PLAYWRIGHT_DOWNLOAD_HOST=https://npmmirror.com/mirrors/playwright/
RUN PLAYWRIGHT_BROWSERS_PATH=/root/.cache/ms-playwright python -m playwright install chromium 2>&1

# 初始化 Playwright 官方测试项目（JS），浏览器沿用 Python playwright 已安装的
WORKDIR /app/pw_tests
RUN npm config set registry https://registry.npmmirror.com && \
    npm init -y && \
    npm install @playwright/test@1.48.0

WORKDIR /app

# 复制应用代码
COPY . .

# 设置 Playwright 浏览器路径（与 Python playwright 共享）
ENV PLAYWRIGHT_BROWSERS_PATH=/root/.cache/ms-playwright

# 健康检查：通过 HTTP API
HEALTHCHECK --interval=30s --timeout=10s --start-period=30s --retries=3 \
    CMD curl -f http://localhost:5000/api/health || exit 1

# 暴露端口
EXPOSE 5000

# 启动命令
CMD ["python", "-c", "from app import app, socketio, Config; Config.init_app(app); socketio.run(app, host='0.0.0.0', port=5000, debug=False, allow_unsafe_werkzeug=True)"]
