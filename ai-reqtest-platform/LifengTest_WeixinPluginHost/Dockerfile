ARG NODE_BASE_IMAGE=docker.m.daocloud.io/node:22-alpine
FROM ${NODE_BASE_IMAGE}

WORKDIR /app

ARG NPM_REGISTRY=https://registry.npmmirror.com

COPY package*.json ./
# npm ci + BuildKit 缓存挂载，跨构建复用下载缓存
RUN --mount=type=cache,target=/root/.npm \
    npm config set registry "${NPM_REGISTRY}" && npm ci

COPY . ./

EXPOSE 3001

CMD ["npm", "run", "start"]
