FROM docker.m.daocloud.io/python:3.11-slim
WORKDIR /app

ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1

# 优化 apt 源并安装运行时依赖（自动检测 Debian 版本号）
RUN rm -f /etc/apt/sources.list.d/*.sources && \
    apt-get update --fix-missing && apt-get install -y debian-archive-keyring && \
    CODENAME=$(grep -oP 'VERSION_CODENAME=\K.*' /etc/os-release) && \
    echo "deb http://deb.debian.org/debian/ ${CODENAME} main non-free-firmware" > /etc/apt/sources.list && \
    echo "deb http://deb.debian.org/debian/ ${CODENAME}-updates main non-free-firmware" >> /etc/apt/sources.list && \
    echo "deb http://security.debian.org/debian-security ${CODENAME}-security main" >> /etc/apt/sources.list && \
    apt-get update --fix-missing && \
    apt-get install -y --no-install-recommends default-mysql-client curl && \
    rm -rf /var/lib/apt/lists/*

COPY requirements.txt .

# pip 安装（only-binary + BuildKit 缓存）
RUN --mount=type=cache,target=/root/.cache/pip \
    pip config set global.index-url https://mirrors.aliyun.com/pypi/simple/ && \
    pip install --no-cache-dir --default-timeout=120 --retries 5 --only-binary :all: -r requirements.txt

COPY app.py .
COPY index.html /app/static/index.html
COPY src/i18n/ /app/static/src/i18n/

EXPOSE 5003
HEALTHCHECK --interval=30s --timeout=5s --retries=3 CMD curl -f http://localhost:5003/api/health || exit 1
CMD ["python", "app.py"]
