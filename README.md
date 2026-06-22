# AI 软件质量平台

> AI 驱动的软件测试自动化平台集群 — 覆盖性能测试、UI自动化、移动端测试、需求测试全流程。

## 🏗 系统架构

```
                         ┌──────────────────────┐
                         │   AI-Platform-Portal  │  ← 统一门户 / JWT 认证
                         └──────────┬───────────┘
                                    │
        ┌───────────────┬───────────┼───────────┬───────────────┐
        ▼               ▼           ▼           ▼               ▼
┌──────────────┐ ┌──────────────┐ ┌──────────────┐ ┌──────────────────────┐
│ JMeter       │ │ Playwright   │ │ Mobile       │ │ ReqTest              │
│ 性能测试      │ │ UI自动化      │ │ 移动端测试    │ │ 需求测试一体化         │
└──────┬───────┘ └──────┬───────┘ └──────┬───────┘ └──────────┬───────────┘
       │                │                │                     │
       └────────────────┴────────────────┴─────────────────────┘
                                    │
                                    ▼
                          ┌──────────────────┐
                          │     MySQL 8.0     │  ← 共享数据库
                          └──────────────────┘
```

## 📦 模块总览

| 模块 | 说明 | 技术栈 | 端口 |
|------|------|--------|------|
| [**ai-reqtest-platform**](ai-reqtest-platform/) | 需求-测试一体化核心平台 (LifengTest) | Django + Vue3 + MCP | 8000/3005 |
| [**ai-jmeter-platform**](ai-jmeter-platform/) | JMeter 性能测试管理 | Python + React/Ant Design | 8001/3001 |
| [**ai-playwright-platform**](ai-playwright-platform/) | Playwright 浏览器自动化测试 | Python + React | 8002/3002 |
| [**ai-mobile-platform**](ai-mobile-platform/) | AI 驱动移动端自动化测试 | Kotlin/Gradle + React | 8003/3003 |
| [**ai-platform-portal**](ai-platform-portal/) | 统一门户入口 / JWT SSO 认证 | Python Flask | 8004 |
| [**data**](data/) | 共享 Prompt 模板与初始化数据 | JSON | — |
| [**scripts**](scripts/) | 部署与运维脚本 | PowerShell/Bash | — |

## 🚀 快速开始

### Docker Compose 一键部署

```bash
# 1. 克隆仓库
git clone https://github.com/plfmail/AI-SoftwareQualityPlatform.git
cd AI-SoftwareQualityPlatform

# 2. 配置环境变量
cp .env.example .env
# 编辑 .env，填写 API Keys 等必要配置

# 3. 启动全部服务
docker-compose up -d

# 4. 初始化数据库
docker-compose exec mysql mysql -u root -p < init_auth.sql
docker-compose exec mysql mysql -u root -p < init_triggers.sql
```

启动后访问：
- 统一门户: http://localhost:8004
- LifengTest Django: http://localhost:8000
- JMeter 平台后端: http://localhost:8001
- Playwright 平台后端: http://localhost:8002

### 服务端口映射

| 服务 | Docker 容器 | 宿主机端口 |
|------|------------|-----------|
| MySQL | `mysql` | 8919 |
| JMeter Backend | `jmeter_backend` | 8001 |
| JMeter Frontend | `jmeter_frontend` | 3001 |
| Playwright Backend | `playwright_backend` | 8002 |
| Playwright Frontend | `playwright_frontend` | 3002 |
| Portal | `portal` | 8004 |

## 🔑 环境变量

核心环境变量见 `.env.example`，各模块独立配置参见其 README。

| 变量 | 说明 | 默认值 |
|------|------|--------|
| `DATABASE_TYPE` | 数据库类型 (`postgres` / `sqlite`) | `postgres` |
| `POSTGRES_HOST` | PostgreSQL 主机 | `127.0.0.1` |
| `POSTGRES_PORT` | PostgreSQL 端口 | `8919` |
| `POSTGRES_DB` | 数据库名称 | `lifengtest_dev` |
| `POSTGRES_USER` | 数据库用户 | `postgres` |
| `POSTGRES_PASSWORD` | 数据库密码 | — |
| `DJANGO_SECRET_KEY` | Django 密钥 | — |
| `SHARED_JWT_SECRET` | JWT 签名密钥 (跨平台共享) | — |
| `AI_API_KEY` | AI API 密钥 | — |

## 🧩 核心功能矩阵

| 能力 | ReqTest | JMeter | Playwright | Mobile |
|------|:---:|:---:|:---:|:---:|
| 需求管理 | ✅ | — | — | — |
| 接口测试 | ✅ | — | — | — |
| 测试用例管理 | ✅ | — | ✅ | — |
| 性能压测 | — | ✅ | — | — |
| Nmap 安全扫描 | ✅ | ✅ | — | — |
| UI 自动化 | — | — | ✅ | — |
| 移动端自动化 | — | — | — | ✅ |
| AI 驱动执行 | ✅ | ✅ | ✅ | ✅ |
| 企业微信集成 | ✅ | — | — | — |
| MCP 协议 | ✅ | — | ✅ | — |
| 知识库管理 | ✅ | — | — | — |

## 📁 目录结构

```
03AI质量平台/
├── docker-compose.yml          # 全局 Docker 编排
├── init_auth.sql               # 数据库初始化 - 认证
├── init_triggers.sql           # 数据库初始化 - 触发器
├── .env.example                # 环境变量模板
│
├── ai-reqtest-platform/        # LifengTest 核心平台
│   ├── LifengTest_Django/      # Django 后端核心
│   ├── LifengTest_Vue/         # Vue3 前端
│   ├── LifengTest_MCP/         # MCP 服务
│   ├── LifengTest_Portal/      # 子门户
│   ├── LifengTest_Actuator/    # 执行器
│   ├── LifengTest_Skills/      # 技能包 (8个技能)
│   └── LifengTest_WeixinPluginHost/  # 企微插件
│
├── ai-jmeter-platform/         # 性能测试平台
│   ├── backend/                # Python 后端
│   ├── frontend/               # React 前端
│   ├── database/               # 数据库脚本
│   └── storage/                # JMX脚本存储
│
├── ai-playwright-platform/     # 浏览器自动化
│   ├── backend/                # Python 后端
│   ├── frontend/               # React 前端
│   ├── database/               # 数据库脚本
│   └── storage/                # 测试脚本存储
│
├── ai-mobile-platform/         # 移动端测试
│   ├── src/main/kotlin/        # Kotlin 核心
│   ├── web/                    # React 前端
│   └── database/               # 数据库脚本
│
├── ai-platform-portal/         # 统一门户
│   ├── app.py                  # 主入口
│   ├── portal-backend.py       # 后端逻辑
│   └── database/               # 数据库脚本
│
├── data/                       # 共享数据
├── scripts/                    # 运维脚本
└── docs/                       # 全局文档
```

## 🔒 安全说明

- `.env` 文件已加入 `.gitignore`，API Key 不会泄露至仓库
- 所有平台通过 `SHARED_JWT_SECRET` 实现单点登录
- 生产环境务必修改所有默认密码和密钥
- 数据库端口仅在内网暴露

## 📄 License

Internal Use — AI 软件质量平台
