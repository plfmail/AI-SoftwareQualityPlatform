# ============================================================
# Playwright AI Platform - Frontend (React + Vite + Nginx)
# ============================================================

# ---- Stage 1: Build ----
FROM docker.m.daocloud.io/node:20-alpine AS build_stage

WORKDIR /app

ARG VITE_API_BASE_URL
ENV VITE_API_BASE_URL=${VITE_API_BASE_URL}

# 复制依赖文件并安装（利用 Docker 缓存层）
COPY package*.json ./
RUN npm install --registry=https://registry.npmmirror.com --legacy-peer-deps

# 复制源代码并构建
COPY . .
RUN npx vite build

# ---- Stage 2: Serve ----
FROM docker.m.daocloud.io/nginx:1.25-alpine AS serve_stage

# 复制 nginx 配置
COPY --from=build_stage /app/dist /usr/share/nginx/html
COPY nginx.conf /etc/nginx/conf.d/default.conf

EXPOSE 3000

# nginx 前台运行
CMD ["nginx", "-g", "daemon off;"]
