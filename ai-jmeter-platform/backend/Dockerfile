# ============================================================
# JMeter AI Platform - Backend (Flask + Flask-SocketIO)
# ============================================================

FROM docker.m.daocloud.io/python:3.11-slim

# 防止 Python 缓冲输出
ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1

WORKDIR /app

# 配置国内 apt 镜像源（阿里云），安装 keyring 解决 security.debian.org 验证问题
# 先用默认源装 keyring，再配镜像源
RUN rm -f /etc/apt/sources.list.d/*.sources && \
    apt-get update --fix-missing && apt-get install -y debian-archive-keyring && \
    echo 'deb http://mirrors.aliyun.com/debian/ trixie main non-free-firmware' > /etc/apt/sources.list && \
    echo 'deb http://mirrors.aliyun.com/debian/ trixie-updates main non-free-firmware' >> /etc/apt/sources.list && \
    echo 'deb http://mirrors.aliyun.com/debian-security/ trixie-security main' >> /etc/apt/sources.list && \
    apt-get update --fix-missing && apt-get install -y --no-install-recommends \
    default-jre-headless \
    default-mysql-client \
    curl \
    unzip \
    nmap \
    && rm -rf /var/lib/apt/lists/*

# 下载并安装 JMeter 5.6.3
ARG JMETER_VERSION=5.6.3
ARG JMETER_HOME=/usr/local/jmeter

COPY download-jmeter.sh /tmp/download-jmeter.sh
RUN sed -i 's/\r$//' /tmp/download-jmeter.sh && \
    chmod +x /tmp/download-jmeter.sh && \
    /tmp/download-jmeter.sh ${JMETER_VERSION} ${JMETER_HOME} || \
    (echo "[WARN] JMeter auto-download failed, will use mounted volume if available" && mkdir -p ${JMETER_HOME})

# 复制依赖文件
COPY requirements.txt .

# 安装 Python 依赖（使用阿里云 pip 镜像）
RUN pip config set global.index-url https://mirrors.aliyun.com/pypi/simple/ && \
    pip install --no-cache-dir --default-timeout=120 --retries 5 -r requirements.txt

# 复制应用代码
COPY . .

# 设置 JMeter PATH
ENV PATH="${JMETER_HOME}/bin:${PATH}"
ENV JMETER_HOME=${JMETER_HOME}

# 健康检查：通过 HTTP API
HEALTHCHECK --interval=30s --timeout=10s --start-period=30s --retries=3 \
    CMD curl -f http://localhost:5000/api/health || exit 1

# 暴露端口
EXPOSE 5000

# 启动命令
CMD ["python", "-c", "from app import app, socketio, Config; Config.init_app(app); socketio.run(app, host='0.0.0.0', port=5000, debug=False, allow_unsafe_werkzeug=True)"]
