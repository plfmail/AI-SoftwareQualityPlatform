# AI 质量平台统一门户

## 项目简介

AI 质量平台统一门户（AI Platform Portal）是整个 AI 质量平台的统一认证入口和导航中心。基于 Flask 构建，提供统一的用户登录、JWT Token 签发与验证服务，并作为各测试子平台的导航枢纽，实现跨平台的单点登录（SSO）。

## 技术栈

| 层级 | 技术 |
|------|------|
| 后端 | Python 3, Flask 3.0 |
| 数据库 | MySQL 8.0 + SQLAlchemy |
| 认证 | JWT (PyJWT), Bcrypt 密码哈希 |
| 容器化 | Docker, Docker Compose |
| 国际化 | JSON i18n (中文/英文) |

## 目录结构

```
ai-platform-portal/
├── src/
│   └── i18n/                     # 国际化资源
│       ├── en.json              # 英文翻译
│       └── zh.json              # 中文翻译
├── database/
│   └── init-auth.sql            # 认证数据库初始化脚本
├── app.py                       # Flask 主应用（登录 + 平台导航）
├── portal-backend.py            # Portal 后端服务
├── index.html                   # 静态首页
├── Dockerfile                   # Docker 镜像
├── nginx.conf.back              # Nginx 配置备份
├── requirements.txt             # Python 依赖
└── .env                         # 环境变量配置
```

## 核心功能

- **统一用户认证**：集中管理所有平台的用户账号和密码（Bcrypt 加密存储）
- **JWT Token 签发**：生成共享 JWT Token，各子平台通过 `SHARED_JWT_SECRET` 验证
- **单点登录（SSO）**：一次登录即可访问 JMeter 平台、Playwright 平台、LifengTest 平台
- **平台导航**：提供测试平台的统一入口页面
- **Docker 容器管理**：可选集成 Docker SDK，支持各平台容器的启停控制
- **平台状态监控**：实时检测各子平台的运行状态

## 快速开始

### 前置条件

- Docker & Docker Compose
- MySQL 8.0

### Docker 部署

```bash
# 1. 配置环境变量
cp .env.example .env
# 编辑 .env，设置 DATABASE_URL 和 SHARED_JWT_SECRET

# 2. 构建并启动
docker build -t ai-platform-portal .
docker run -d -p 5003:5003 \
  -e DATABASE_URL="mysql+pymysql://root:root123456@mysql:3306/auth?charset=utf8mb4" \
  -e SHARED_JWT_SECRET="your-secret-key" \
  ai-platform-portal
```

### 本地开发

```bash
pip install -r requirements.txt
python app.py
# Portal 将在 http://localhost:5003 运行
```

## 环境变量说明

| 变量名 | 必填 | 默认值 | 说明 |
|--------|------|--------|------|
| `DATABASE_URL` | 是 | `mysql+pymysql://root:root123456@127.0.0.1:3306/auth?charset=utf8mb4` | MySQL 数据库连接串 |
| `SECRET_KEY` | 否 | `ai-platform-sso-secret-2026-v1` | Flask 应用密钥 |
| `SHARED_JWT_SECRET` | 是 | `ai-platform-sso-secret-2026-v1` | JWT 签名密钥（需与各子平台一致） |
| `TOKEN_EXPIRE_HOURS` | 否 | `24` | JWT Token 过期时间（小时） |

## 平台容器映射

Portal 管理以下子平台的 Docker 容器：

| 平台 | 容器名称 |
|------|----------|
| JMeter 平台 | `ai_jmeter_backend`, `ai_jmeter_frontend` |
| Playwright 平台 | `ai_playwright_backend`, `ai_playwright_frontend` |
| LifengTest 平台 | `lifengtest_mysql`, `lifengtest_postgres`, `lifengtest_redis`, `lifengtest_qdrant`, `lifengtest_portal`, `lifengtest_django`, `lifengtest_celery_worker`, `lifengtest_celery_beat`, `lifengtest_frontend`, `lifengtest_mcp`, `lifengtest_weixin` |

## 统一认证流程

```
用户浏览器
    │
    ▼
┌─────────────────┐
│  Portal (5003)   │  1. 用户名/密码登录
│  Flask + MySQL   │  2. Bcrypt 密码验证
│                  │  3. 签发 JWT Token
└────────┬─────────┘
         │ JWT Token (SHARED_JWT_SECRET)
         │
    ┌────┴────┬──────────┐
    ▼         ▼          ▼
 JMeter   Playwright  LifengTest
 (5000)     (5005)    (8000)
 各子平台公钥验证 Token
```
