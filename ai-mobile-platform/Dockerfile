# Stage 1: Build React frontend
FROM node:22-alpine AS frontend-builder
WORKDIR /app/web

# Firebase config (injected at build time, optional — app falls back to localStorage)
ARG VITE_FIREBASE_API_KEY
ARG VITE_FIREBASE_AUTH_DOMAIN
ARG VITE_FIREBASE_PROJECT_ID
ARG VITE_FIREBASE_STORAGE_BUCKET
ARG VITE_FIREBASE_MESSAGING_SENDER_ID
ARG VITE_FIREBASE_APP_ID
ENV VITE_FIREBASE_API_KEY=${VITE_FIREBASE_API_KEY}
ENV VITE_FIREBASE_AUTH_DOMAIN=${VITE_FIREBASE_AUTH_DOMAIN}
ENV VITE_FIREBASE_PROJECT_ID=${VITE_FIREBASE_PROJECT_ID}
ENV VITE_FIREBASE_STORAGE_BUCKET=${VITE_FIREBASE_STORAGE_BUCKET}
ENV VITE_FIREBASE_MESSAGING_SENDER_ID=${VITE_FIREBASE_MESSAGING_SENDER_ID}
ENV VITE_FIREBASE_APP_ID=${VITE_FIREBASE_APP_ID}

COPY web/package.json web/package-lock.json ./
RUN npm config set registry https://registry.npmmirror.com && npm ci
COPY web/ ./
RUN npm run build

# Stage 2: Build Kotlin/Ktor backend (with frontend static files)
FROM eclipse-temurin:21-jdk-jammy AS backend-builder
WORKDIR /app

# Gradle wrapper + build config (cache dependencies)
COPY gradlew gradlew.bat ./
COPY gradle/ gradle/
COPY build.gradle.kts settings.gradle.kts gradle.properties ./
RUN chmod +x gradlew && ./gradlew dependencies --no-daemon 2>/dev/null || true

# Source code
COPY src/ src/

# Copy built frontend into static resources
COPY --from=frontend-builder /app/web/dist/ src/main/resources/static/

# Build distribution
RUN ./gradlew installDist --no-daemon -x test

# Stage 3: Runtime
FROM eclipse-temurin:21-jre-jammy
WORKDIR /app

# Install ADB client for communication with the host's ADB server via TCP
RUN echo 'deb https://mirrors.aliyun.com/ubuntu jammy main restricted universe multiverse' > /etc/apt/sources.list && \
    echo 'deb https://mirrors.aliyun.com/ubuntu jammy-updates main restricted universe multiverse' >> /etc/apt/sources.list && \
    echo 'deb https://mirrors.aliyun.com/ubuntu jammy-security main restricted universe multiverse' >> /etc/apt/sources.list && \
    apt-get update && \
    apt-get install -y --no-install-recommends android-tools-adb && \
    rm -rf /var/lib/apt/lists/*

COPY --from=backend-builder /app/build/install/mobile-tester-agent/ ./

# Directory for screenshots / recordings pulled from devices
RUN mkdir -p /app/output

EXPOSE 3006

ENTRYPOINT ["./bin/mobile-tester-agent"]
