# LifengTest 需求测试一体化平台

## 项目简介

LifengTest 是一个基于 Django REST Framework + Vue 3 构建的 AI 驱动测试自动化平台。平台以"需求驱动测试"为核心理念，通过深度集成 LangChain/LangGraph、MCP (Model Context Protocol)、知识库管理和多 AI 模型编排，实现从需求评审、测试用例智能生成、API/UI 自动化测试到定时任务调度的全链路测试管理。是 AI 质量平台的核心模块。

## 技术栈

| 层级 | 技术 |
|------|------|
| 后端 | Python 3, Django REST Framework, Celery |
| 前端 | Vue 3, TypeScript, Vite, Arco Design, TailwindCSS |
| AI 框架 | LangChain, LangGraph, OpenAI / DeepSeek 兼容 |
| 数据库 | PostgreSQL 16, MySQL 8.0, Qdrant (向量), Redis 7 |
| 容器化 | Docker, Docker Compose |
| 认证 | JWT (共享密钥 SSO), API Key |
| 测试引擎 | HttpRunner, Playwright |
| 文档 | VitePress |
| 企业集成 | 企业微信插件宿主 |

## 目录结构

```
ai-reqtest-platform/
├── LifengTest_Django/                # Django 后端
│   ├── accounts/                     # 用户账户管理
│   ├── api_interfaces/               # API 接口定义与管理
│   ├── api_testcases/                # API 测试用例 (models, runner, tasks)
│   ├── api_testtasks/                # API 测试任务 (models, services, state machine)
│   ├── api_environments/             # 测试环境管理
│   ├── api_keys/                     # API Key 认证与权限
│   ├── api_functions/                # 公共函数库
│   ├── api_modules/                  # API 模块管理
│   ├── api_database_configs/         # 数据库配置管理
│   ├── api_load_testing/             # 负载测试 (JMeter 集成)
│   ├── api_sync/                     # API 数据同步
│   ├── projects/                     # 项目管理 (多租户)
│   ├── knowledge/                    # 知识库管理 (Chroma/Qdrant + Embedding)
│   ├── skills/                       # 技能包管理
│   ├── mcp_tools/                    # MCP 工具配置与持久化客户端
│   ├── platforms/                    # 平台连接器 (JMeter, Playwright)
│   ├── requirements/                 # 需求评审 (AI 分析, DOCX 集成)
│   ├── langgraph_integration/        # LangGraph 集成 (LLM 配置, Chat, Token)
│   ├── orchestrator_integration/     # Agent 编排器 (内置工具, 任务编排)
│   ├── ui_automation/                # UI 自动化 (WebSocket, Trace)
│   ├── weixin_integration/           # 企业微信集成
│   ├── task_center/                  # 定时任务调度 (Celery Beat)
│   ├── testcases/                    # 测试用例 (模块, 套件, 执行, 报告)
│   ├── testcase_templates/           # 测试用例模板导入导出
│   ├── prompts/                      # Prompt 模板管理
│   ├── httprunner/                   # HttpRunner 测试引擎
│   ├── lifengtest_django/            # Django 项目配置 (settings, celery, asgi)
│   ├── locale/                       # 国际化
│   ├── data/logs/                    # 运行日志
│   ├── docs/                         # 内部文档
│   ├── manage.py                     # Django 管理入口
│   ├── requirements.txt              # Python 依赖
│   └── Dockerfile
├── LifengTest_Vue/                   # Vue 3 前端
│   ├── src/
│   │   ├── views/                    # 主视图 (Dashboard, 项目管理, 用户管理...)
│   │   ├── features/                 # 功能模块
│   │   │   ├── api-testing/          # API 测试 (components, services, stores, views)
│   │   │   ├── knowledge/            # 知识库 (components, services, views)
│   │   │   ├── langgraph/            # LangGraph 配置 (components, services, views)
│   │   │   ├── prompts/              # Prompt 管理
│   │   │   ├── requirements/         # 需求评审
│   │   │   ├── skills/               # 技能管理
│   │   │   ├── task-center/          # 任务中心
│   │   │   ├── testcase-templates/   # 模板管理
│   │   │   └── ui-automation/        # UI 自动化
│   │   ├── components/               # 通用组件 (testcase, permission, organization)
│   │   ├── composables/              # 组合式函数
│   │   ├── services/                 # API 服务层 (15+ service 文件)
│   │   ├── store/                    # Pinia 状态管理
│   │   ├── router/                   # Vue Router
│   │   ├── i18n/                     # 国际化适配
│   │   ├── layouts/                  # 布局组件
│   │   ├── utils/                    # 工具函数
│   │   └── config/api.ts             # API 配置
│   ├── public/                       # 静态资源
│   ├── dist/                         # 构建产物
│   ├── docs/                         # 前端文档
│   ├── Dockerfile
│   ├── nginx.conf
│   ├── vite.config.ts
│   └── package.json
├── LifengTest_MCP/                   # MCP 服务器
│   ├── LifengTest_tools.py           # 工具定义
│   ├── ms_mcp_api.py                 # MS 平台 API
│   ├── playwright-mcp-config.json    # Playwright MCP 配置
│   ├── supervisord.conf              # 进程管理
│   ├── Dockerfile
│   └── requirements.txt
├── LifengTest_Portal/                # 统一认证门户
│   ├── app.py                        # Flask 认证服务
│   ├── database/init-auth.sql        # 认证数据库
│   ├── src/i18n/                     # 国际化
│   └── Dockerfile
├── LifengTest_Actuator/              # 测试执行器
│   └── gui/                          # GUI 工具
├── LifengTest_Skills/                # 技能包集合
│   ├── agent-browser-skill/          # 浏览器代理技能
│   ├── api-automation-skill/         # API 自动化技能
│   ├── draw-skill/                   # 绘图技能 (draw.io)
│   ├── lifengtest_skills/            # LifengTest 工具技能
│   ├── playwright-cli/               # Playwright CLI 技能
│   ├── playwright-skill/             # Playwright 脚本技能
│   ├── ui-automation-skill/          # UI 自动化技能
│   └── weknora-kb-skill/             # 知识库技能
├── LifengTest_WeixinPluginHost/      # 企业微信插件宿主
│   ├── server.ts                     # Koa 服务器
│   ├── Dockerfile
│   └── package.json
├── deploy-scripts/                   # 部署脚本
│   ├── backup-ai-reqtest.ps1         # 备份脚本
│   ├── restore-ai-reqtest.ps1        # 恢复脚本
│   ├── build-baota.js                # 宝塔构建
│   └── build-github.js               # GitHub Pages 构建
├── docs/                             # VitePress 文档站
│   ├── api/                          # API 文档
│   ├── core-concepts/                # 核心概念 (架构, 权限)
│   ├── developer-guide/              # 开发者指南
│   ├── quick-start/                  # 快速开始指南
│   └── index.md                      # 文档首页
├── img/                              # 图片资源
├── docker-compose.yml                # Docker Compose 编排 (12 个服务)
├── .env.example                      # 环境变量示例
├── package.json                      # 根项目配置
└── LICENSE
```

## 核心功能

### 需求管理
- **AI 需求评审**：自动分析需求文档的一致性、完整性、可行性、可测试性
- **DOCX 编辑器集成**：需求文档在线协同编辑
- **需求拆分**：自动拆分大型需求为可测试单元

### 测试用例管理
- **AI 智能生成**：基于需求文档和知识库自动生成测试用例
- **模块化管理**：测试用例模块化分组，支持嵌套层级
- **模板导入导出**：Excel/CSV 模板化用例批量操作
- **测试套件**：可灵活组合的测试套件管理

### API 测试
- **HttpRunner 引擎**：内置 HttpRunner 执行引擎，支持 HTTP/Thrift 协议
- **接口定义管理**：完整的 API 接口定义、参数管理
- **环境管理**：多环境配置切换
- **批处理执行**：批量运行 API 测试任务

### UI 自动化
- **Playwright 集成**：基于 Playwright 的 Web UI 自动化
- **WebSocket 实时推送**：测试步骤实时回传
- **Trace 解析**：Playwright Trace 结果解析
- **批量执行记录**：UI 测试批量执行历史

### AI 能力
- **LangGraph 编排**：多模型配置、多 Agent 协作
- **MCP 工具集成**：可扩展的工具协议，支持远程工具注册
- **知识库管理**：基于 Qdrant 向量数据库的 RAG 能力
- **Prompt 模板**：可定制的中英文 Prompt 模板系统
- **Skill 技能包**：7 个开箱即用的技能包

### 任务调度
- **Celery 异步**：基于 Celery 的异步任务执行
- **定时任务**：支持 Cron 表达式的定时测试任务
- **任务中心**：统一的任务创建、调度、监控

### 企业集成
- **企业微信插件**：支持企业微信机器人消息推送
- **SSO 统一认证**：与 AI 平台 Portal 共享 JWT 认证

## 快速开始

### 前置条件

- Docker & Docker Compose
- AI API Key (支持 OpenAI / DeepSeek 兼容接口)
- 16GB+ RAM（含 Qdrant 向量数据库）

### Docker 部署

```bash
# 1. 复制环境变量
cp .env.example .env
# 编辑 .env，设置必要的配置（AI_API_KEY 等）

# 2. 创建外部网络
docker network create ai_network

# 3. 启动全部服务
docker-compose up -d

# 4. 初始化数据库
docker exec lifengtest_django python manage.py migrate
docker exec lifengtest_django python manage.py init_default_admin
docker exec lifengtest_django python manage.py init_default_prompts
docker exec lifengtest_django python manage.py init_skills

# 5. 访问
# 前端: http://localhost
# Portal: http://localhost:5003
# Django API: http://localhost:8000
# MCP: http://localhost:8006
```

### 文档站

```bash
# 启动 VitePress 文档
npm run docs:dev
```

## 环境变量说明

### 核心配置

| 变量名 | 必填 | 默认值 | 说明 |
|--------|------|--------|------|
| `DJANGO_SECRET_KEY` | 是 | - | Django 密钥 |
| `DJANGO_DEBUG` | 否 | `False` | Django 调试模式 |
| `DJANGO_ALLOWED_HOSTS` | 否 | `*` | 允许访问的域名 |
| `DJANGO_CORS_ALLOWED_ORIGINS` | 否 | `http://localhost` | CORS 允许的源 |
| `SHARED_JWT_SECRET` | 是 | `ai-platform-sso-secret-2026-v1` | SSO JWT 共享密钥 |

### 数据库配置

| 变量名 | 必填 | 默认值 | 说明 |
|--------|------|--------|------|
| `DATABASE_TYPE` | 否 | `postgres` | 数据库类型 (postgres/sqlite) |
| `POSTGRES_HOST` | 否 | - | PostgreSQL 主机 |
| `POSTGRES_PORT` | 否 | `5432` | PostgreSQL 端口 |
| `POSTGRES_DB` | 否 | `lifengtest` | PostgreSQL 数据库名 |
| `POSTGRES_USER` | 否 | `postgres` | PostgreSQL 用户 |
| `POSTGRES_PASSWORD` | 否 | `postgres` | PostgreSQL 密码 |
| `POSTGRES_DB_VARIANT` | 否 | - | 数据库环境变体 (github/pro/dev) |
| `MYSQL_ROOT_PASSWORD` | 否 | `root123456` | MySQL root 密码 (Portal 用) |

### AI 配置

| 变量名 | 必填 | 默认值 | 说明 |
|--------|------|--------|------|
| `AI_API_URL` | 是 | - | AI API 端点地址 |
| `AI_API_KEY` | 是 | - | AI API 密钥 |
| `AI_MODEL` | 否 | - | AI 模型名称 |

### 服务发现

| 变量名 | 必填 | 默认值 | 说明 |
|--------|------|--------|------|
| `LIFENGTEST_BACKEND_URL` | 否 | - | LifengTest 后端地址 |
| `LIFENGTEST_API_KEY` | 否 | `lifengtest-default-mcp-key-2025` | LifengTest API Key |
| `QDRANT_URL` | 否 | `http://qdrant:6333` | Qdrant 向量数据库地址 |
| `WEIXIN_PLUGIN_HOST_URL` | 否 | - | 企业微信插件宿主地址 |
| `DOCX_EDITOR_BASE_URL` | 否 | - | DOCX 编辑器地址 |

### 端口配置

| 变量名 | 默认值 | 说明 |
|--------|--------|------|
| `MYSQL_PORT` | `3306` | MySQL 外部端口 |
| `POSTGRES_PORT` | `8919` | PostgreSQL 外部端口 |
| `REDIS_PORT` | `6379` | Redis 外部端口 |
| `QDRANT_PORT` | `8918` | Qdrant 外部端口 |
| `PORTAL_PORT` | `5003` | Portal 服务端口 |
| `DJANGO_PORT` | `8000` | Django 服务端口 |
| `FRONTEND_PORT` | `80` | 前端 Nginx 端口 |
| `MCP_PORT_8006` | `8006` | MCP 服务端口 |
| `MCP_PORT_8007` | `8007` | MCP Playwright 代理端口 |
| `WEIXIN_PORT` | `8922` | 企业微信插件端口 |

## Docker 服务架构

```
                    ┌─────────────┐
                    │   Nginx 80  │  (frontend)
                    └──────┬──────┘
                           │
        ┌──────────────────┼──────────────────────┐
        │                  │                      │
   ┌────▼─────┐    ┌──────▼──────┐    ┌──────────▼──────────┐
   │ Portal   │    │   Django    │    │        MCP           │
   │ :5003    │    │   :8000     │    │  :8006 (tools)       │
   │ Flask    │    │   DRF       │    │  :8007 (playwright)  │
   └────┬─────┘    └──────┬──────┘    └──────────┬──────────┘
        │                 │                       │
   ┌────▼─────┐    ┌──────▼──────┐                │
   │  MySQL   │    │ PostgreSQL  │                │
   │  :3306   │    │   :5432     │                │
   │ (auth)   │    │  (business) │                │
   └──────────┘    └──────┬──────┘                │
                          │                       │
              ┌───────────┼───────────┐           │
         ┌────▼────┐ ┌────▼────┐ ┌────▼────┐      │
         │  Redis  │ │ Qdrant  │ │ Celery  │      │
         │  :6379  │ │ :6333   │ │ Worker  │      │
         │ (cache) │ │(vectors)│ │ + Beat  │      │
         └─────────┘ └─────────┘ └─────────┘      │
                                                   │
         ┌─────────────────────────────────────────┘
         │
    ┌────▼─────────────┐
    │ Weixin Plugin    │  (profile: weixin)
    │ :8922            │
    └──────────────────┘
```

## CI/CD

项目配置了 `.github/workflows/` 目录用于 GitHub Actions 工作流（具体 Workflow 文件请参见主分支），支持自动化构建、测试和 Docker 镜像发布。
