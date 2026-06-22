# LifengTest Django Backend
FROM docker.m.daocloud.io/python:3.12-slim

ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1

WORKDIR /app

# 安装运行时及编译依赖（自动检测 Debian 版本号 + 阿里云镜像加速）
# 先用默认源装 keyring，再配镜像源（避免 security.debian.org 验证失败）
RUN --mount=type=cache,target=/var/cache/apt,sharing=locked \
    --mount=type=cache,target=/var/lib/apt,sharing=locked \
    apt-get update --fix-missing && apt-get install -y debian-archive-keyring && \
    rm -rf /var/lib/apt/lists/*

RUN --mount=type=cache,target=/var/cache/apt,sharing=locked \
    --mount=type=cache,target=/var/lib/apt,sharing=locked \
    rm -f /etc/apt/sources.list.d/*.sources && \
    CODENAME=$(grep -oP 'VERSION_CODENAME=\K.*' /etc/os-release) && \
    echo "deb http://deb.debian.org/debian/ ${CODENAME} main non-free-firmware" > /etc/apt/sources.list && \
    echo "deb http://deb.debian.org/debian/ ${CODENAME}-updates main non-free-firmware" >> /etc/apt/sources.list && \
    echo "deb http://security.debian.org/debian-security ${CODENAME}-security main" >> /etc/apt/sources.list && \
    apt-get update --fix-missing && \
    apt-get install -y --no-install-recommends \
    postgresql-client curl \
    gcc g++ python3-dev && \
    rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
# pip 缓存挂载 + 编译依赖已装，prefer-binary 优先 wheel，无 wheel 时回退源码编译
RUN --mount=type=cache,target=/root/.cache/pip \
    pip install --no-cache-dir --default-timeout=120 --retries 5 \
    -i https://pypi.tuna.tsinghua.edu.cn/simple \
    --trusted-host pypi.tuna.tsinghua.edu.cn \
    -r requirements.txt

# 构建后清理编译工具链（减小镜像体积）
RUN apt-get remove -y gcc g++ python3-dev && apt-get autoremove -y && rm -rf /var/lib/apt/lists/*

COPY . .

RUN mkdir -p /app/data/logs /app/data/media

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=10s --start-period=30s --retries=3 \
    CMD curl -f http://localhost:8000/api/schema/ || exit 1

# 启动：先 migrate 再启动 daphne
CMD ["sh", "-c", "python manage.py migrate --noinput && python manage.py init_default_admin && daphne -b 0.0.0.0 -p 8000 lifengtest_django.asgi:application"]
