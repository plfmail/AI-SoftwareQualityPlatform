# AI-Mobile 移动端自动化测试平台

## 项目简介

AI-Mobile 移动端自动化测试平台是一个基于 Kotlin/Ktor 构建的 AI 驱动 Android 自动化测试系统。通过集成 Koog Agent 框架和 OpenAI 兼容的大语言模型 API，实现对 Android 设备的智能交互、自主探索测试和自动化报告生成。本平台由 [mobile-tester-agent](https://github.com/plfmail/AImobileTest) 项目演化而来。

> **项目起源**：本项目基于 `mobile-tester-agent` 开源项目，面向 AI 质量平台的统一架构进行了适配和增强，包括统一认证（JWT）、Redis 共享存储、Docker 容器化部署等。

## 技术栈

| 层级 | 技术 |
|------|------|
| 后端服务 | Kotlin, Ktor 3.x, Gradle (Kotlin DSL) |
| AI 框架 | Koog Agents 1.0.0, Koog Prompt Executor |
| 数据库 | Redis 7 |
| 前端 | React, TypeScript, Vite |
| 容器化 | Docker, Docker Compose |
| 认证 | JWT (共享密钥 SSO) |
| AI 后端 | OpenAI / DeepSeek / Gemini / Claude / OpenRouter |

## 目录结构

```
ai-mobile-platform/
├── src/
│   ├── main/
│   │   ├── kotlin/
│   │   │   ├── agent/                  # AI Agent 核心
│   │   │   │   ├── executor/           # 测试执行器
│   │   │   │   ├── model/              # 数据模型
│   │   │   │   │   └── MobileTesterConfig.kt
│   │   │   │   ├── reporting/          # 报告记录器
│   │   │   │   │   └── ReportRecorder.kt
│   │   │   │   ├── strategy/           # 测试策略
│   │   │   │   │   └── TestingStrategy.kt
│   │   │   │   ├── tool/               # 工具集
│   │   │   │   │   └── mobile/test/    # 移动测试工具
│   │   │   │   └── MobileTestAgent.kt  # Agent 主入口
│   │   │   └── server/                 # Ktor 服务器
│   │   │       ├── model/              # 服务端数据模型
│   │   │       ├── Application.kt      # 应用入口
│   │   │       ├── HTTP.kt             # HTTP 客户端配置
│   │   │       ├── JwtVerifier.kt      # JWT 验证
│   │   │       ├── Monitoring.kt       # 监控指标
│   │   │       ├── RedisClient.kt      # Redis 客户端
│   │   │       ├── RedisReportService.kt  # 报告服务
│   │   │       ├── RedisScenarioService.kt # 场景服务
│   │   │       ├── RedisUserService.kt # 用户服务
│   │   │       ├── ReportManifest.kt   # 报告清单
│   │   │       └── Routing.kt          # API 路由
│   │   └── resources/
│   │       ├── application.yaml        # Ktor 配置
│   │       ├── logback.xml             # 日志配置
│   │       └── static/                 # 静态资源
│   └── test/kotlin/server/             # 单元测试
├── web/                                # React 前端
│   ├── src/
│   │   ├── pages/
│   │   │   ├── home/Home.tsx           # 首页
│   │   │   ├── about/About.tsx         # 关于
│   │   │   ├── reports/Reports.tsx     # 报告
│   │   │   ├── scripts/Scripts.tsx     # 脚本
│   │   │   ├── settings/Settings.tsx   # 设置
│   │   │   └── users/Users.tsx         # 用户
│   │   ├── i18n/                       # 国际化
│   │   ├── App.tsx                     # 主应用组件
│   │   └── main.tsx                    # 入口文件
│   ├── .env.example                    # 环境变量示例
│   └── vite.config.ts                  # Vite 配置
├── output/
│   └── reports/latest/                 # 最新测试报告
├── database/
│   └── schema.sql                      # 数据库初始化脚本
├── docs/                               # 文档
│   ├── architecture.md                 # 架构文档
│   ├── api.md                          # API 文档
│   ├── ai-agent.md                     # AI Agent 文档
│   └── getting-started.md              # 入门指南
├── build.gradle.kts                    # Gradle 构建脚本
├── gradle.properties                   # Gradle 属性配置
├── settings.gradle.kts                 # Gradle 设置
├── docker-compose.yml                  # Docker 编排
├── Dockerfile                          # 多阶段构建
├── start.sh                            # 启动脚本
└── .env.example                        # 环境变量示例
```

## 核心功能

- **AI 驱动测试执行**：基于 Koog Agent 框架，由大模型自主决策测试步骤，调用 ADB 工具操控 Android 设备
- **Android 设备交互**：通过 ADB 与 Android 设备通信，支持截图、点击、滑动、输入等操作
- **测试场景管理**：Redis 持久化的测试场景创建、列表、更新、删除
- **测试报告生成**：自动记录测试步骤、截图、日志，生成结构化报告清单
- **多模型支持**：支持 OpenAI、DeepSeek、Gemini、Claude、OpenRouter 等多种 AI 后端
- **统一认证**：通过共享 JWT 密钥与 AI 质量平台 Portal 实现单点登录
- **Redis 共享存储**：使用 Redis 持久化用户、场景、报告数据

## 快速开始

### 前置条件

- JDK 21+
- Android SDK / ADB 工具
- 已连接的 Android 设备或模拟器
- Docker & Docker Compose
- 至少一个 AI 模型 API Key

### Docker 部署

```bash
# 1. 复制并编辑环境变量
cp .env.example .env
# 编辑 .env，至少设置 DEEP_SEEK_KEY

# 2. 创建外部网络和卷
docker network create ai_network
docker volume create 03ai_redis_data

# 3. 启动服务
docker-compose up -d

# 4. 访问前端
# http://localhost:3006
```

### 本地开发

```bash
# 使用 Gradle Wrapper 构建运行
./gradlew build
./gradlew run

# 或使用启动脚本
./start.sh
```

## 环境变量说明

| 变量名 | 必填 | 默认值 | 说明 |
|--------|------|--------|------|
| `DEEP_SEEK_KEY` | 是 | - | DeepSeek API 密钥 |
| `GEMINI_API_KEY` | 否 | - | Google Gemini API 密钥 |
| `CLAUDE_API_KEY` | 否 | - | Anthropic Claude API 密钥 |
| `OPEN_ROUTER` | 否 | - | OpenRouter API 密钥 |
| `SHARED_JWT_SECRET` | 否 | `ai-platform-sso-secret-2026-v1` | SSO 共享 JWT 密钥 |
| `ANDROID_ADB_SERVER_ADDRESS` | 否 | `host.docker.internal` | ADB 服务器地址 |
| `ANDROID_ADB_SERVER_PORT` | 否 | `5037` | ADB 服务器端口 |
| `HOME_PATH` | 否 | `/app/output` | 报告输出目录 |
| `REDIS_PORT` | 否 | `6379` | Redis 服务端口 |
| `MOBILE_TESTER_PORT` | 否 | `3006` | 移动测试服务端口 |
| `VITE_FIREBASE_*` | 否 | - | Firebase 配置（可选，不回退到本地存储） |
