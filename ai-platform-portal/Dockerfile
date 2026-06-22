FROM docker.m.daocloud.io/python:3.11-slim
WORKDIR /app

ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1

# 先用默认源装 keyring，再配 163 镜像源
RUN rm -f /etc/apt/sources.list.d/*.sources && \
    apt-get update --fix-missing && apt-get install -y debian-archive-keyring && \
    echo 'deb http://deb.debian.org/debian/ trixie main non-free-firmware' > /etc/apt/sources.list && \
    echo 'deb http://deb.debian.org/debian/ trixie-updates main non-free-firmware' >> /etc/apt/sources.list && \
    echo 'deb http://security.debian.org/debian-security trixie-security main' >> /etc/apt/sources.list && \
    apt-get update --fix-missing && apt-get install -y --no-install-recommends default-mysql-client curl && \
    rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip config set global.index-url https://mirrors.aliyun.com/pypi/simple/ && pip install --no-cache-dir --default-timeout=120 --retries 5 -r requirements.txt

COPY portal-backend.py app.py
COPY index.html /app/static/index.html
COPY src/ /app/static/src/

EXPOSE 5003
HEALTHCHECK --interval=30s --timeout=5s --retries=3 CMD curl -f http://localhost:5003/api/health || exit 1
CMD ["python", "app.py"]
