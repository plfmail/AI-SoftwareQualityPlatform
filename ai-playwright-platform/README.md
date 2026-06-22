# AI-Playwright 浏览器自动化测试平台

## 项目简介

AI-Playwright 浏览器自动化测试平台是一个基于 AI 的 Web UI 自动化测试管理系统。通过集成大语言模型，实现 Playwright 和 Pytest 测试脚本的智能生成、管理、执行与报告分析，为 Web 应用的 UI 自动化测试提供一站式解决方案。

## 技术栈

| 层级 | 技术 |
|------|------|
| 后端 | Python 3, Flask, SQLAlchemy |
| 前端 | React, Vite, Ant Design |
| 数据库 | MySQL 8.0 |
| 容器化 | Docker, Docker Compose |
| AI | OpenAI API / 兼容接口 |
| 测试引擎 | Playwright, Pytest |
| 反向代理 | Nginx |

## 目录结构

```
ai-playwright-platform/
├── backend/                       # Flask 后端
│   ├── api/                       # REST API 路由
│   │   ├── analyze.py             # AI 分析接口
│   │   ├── auth.py                # 认证接口
│   │   ├── chat.py                # 聊天接口
│   │   ├── config.py              # 配置管理接口
│   │   ├── dashboard.py           # 仪表盘
│   │   ├── data.py                # 测试数据管理
│   │   ├── health.py              # 健康检查
│   │   ├── log.py                 # 日志接口
│   │   ├── playwright.py          # Playwright 执行接口
│   │   ├── prompt.py              # Prompt 模板接口
│   │   ├── pytest.py              # Pytest 执行接口
│   │   ├── report.py              # 报告接口
│   │   ├── script.py              # 脚本管理
│   │   ├── sonarqube.py           # SonarQube 集成
│   │   └── user.py                # 用户管理
│   ├── services/                  # 业务服务层
│   │   ├── ai_service.py          # AI 服务
│   │   ├── openai_service.py      # OpenAI 客户端
│   │   └── report_service.py      # 报告生成服务
│   ├── utils/
│   ├── tests/
│   │   └── conftest.py            # Pytest 配置
│   ├── storage/
│   │   ├── playwright_scripts/    # Playwright 脚本
│   │   ├── playwright_results/    # Playwright 结果
│   │   ├── pytest_scripts/        # Pytest 脚本
│   │   └── pytest_results/        # Pytest 结果
│   ├── app.py                     # Flask 应用入口
│   ├── config.py                  # 配置管理
│   ├── models.py                  # 数据模型
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/                      # React 前端
│   ├── src/
│   │   ├── components/
│   │   │   ├── Common/            # 通用组件
│   │   │   ├── ChatPanel.jsx      # 聊天面板
│   │   │   ├── PlaywrightBatchPanel.jsx  # Playwright 批处理
│   │   │   └── PytestBatchPanel.jsx      # Pytest 批处理
│   │   ├── hooks/
│   │   │   ├── useApi.js          # API Hook
│   │   │   ├── useTestStatus.js   # 测试状态 Hook
│   │   │   └── useWebSocket.js    # WebSocket Hook
│   │   ├── i18n/
│   │   │   └── locales/ (en.json, zh.json)
│   │   ├── pages/
│   │   │   ├── Dashboard.jsx
│   │   │   ├── Login.jsx
│   │   │   ├── PromptManager.jsx
│   │   │   ├── Reports.jsx
│   │   │   ├── ScriptAnalyzer.jsx
│   │   │   ├── Settings.jsx
│   │   │   ├── TestData.jsx
│   │   │   ├── TestLab.jsx
│   │   │   └── UserManage.jsx
│   │   └── services/
│   │       ├── api.js             # API 封装
│   │       └── config.js          # 配置
│   ├── Dockerfile
│   ├── nginx.conf
│   ├── vite.config.js
│   └── package.json
├── database/
│   ├── schema.sql                 # 建表脚本
│   ├── ER_DIAGRAM.md              # ER 图文档
│   └── migration_001_state_machine.sql
├── migrations/                    # 数据库迁移
├── storage/                       # 持久化存储
│   ├── data/
│   ├── logs/
│   ├── reports/
│   └── scripts/
├── docs/                          # 文档
├── test/
│   └── test_state_machine.py      # 状态机测试
├── docker-compose.yml
├── start.sh                       # Linux 启动脚本
├── start.bat                      # Windows 启动脚本
├── start-docker.sh                # Docker 启动脚本
├── start-docker.bat               # Docker 启动脚本 (Win)
├── .env.example
└── .env.docker
```

## 核心功能

- **Playwright 脚本智能生成**：基于自然语言描述，AI 自动生成 Playwright 测试脚本
- **Pytest 集成**：支持 Pytest 测试脚本的管理与批量执行
- **UI 自动化测试**：全面的 Web UI 自动化测试能力
- **批量测试执行**：批量选择和运行多个 Playwright/Pytest 脚本
- **SonarQube 集成**：代码质量静态分析
- **AI 辅助分析**：基于大模型分析测试结果，提供修改建议
- **测试报告生成**：自动化 HTML/JSON 报告生成
- **WebSocket 实时推送**：测试状态实时更新
- **用户与权限管理**：多用户角色管理与访问控制
- **Prompt 模板管理**：可定制的 AI Prompt 模板

## 快速开始

### 前置条件

- Docker & Docker Compose
- OpenAI API Key（或兼容的 API 端点）

### Docker 部署（推荐）

```bash
# 1. 复制环境变量
cp .env.example .env
# 编辑 .env，至少设置 OPENAI_API_KEY

# 2. 启动服务
docker-compose up -d

# 3. 访问前端
# http://localhost:3002
```

### 本地开发

```bash
# 后端
cd backend
pip install -r requirements.txt
python app.py

# 前端
cd frontend
npm install
npm run dev
```

### 启动脚本

```bash
# Linux/Mac
./start.sh              # 本地开发
./start-docker.sh       # Docker 环境

# Windows
start.bat               # 本地开发
start-docker.bat        # Docker 环境
```

## 环境变量说明

| 变量名 | 必填 | 默认值 | 说明 |
|--------|------|--------|------|
| `OPENAI_API_KEY` | 是 | - | OpenAI API 密钥（或兼容服务） |
| `OPENAI_BASE_URL` | 否 | `https://dashscope.aliyuncs.com/compatible-mode/v1` | API 端点地址 |
| `MODEL` | 否 | `deepseek-v4-pro` | 使用的 AI 模型 |
| `SECRET_KEY` | 否 | `playwright-ai-platform-secret-key-2026` | Flask 密钥 |
| `FLASK_ENV` | 否 | `production` | Flask 运行环境 |
| `DB_HOST` | 否 | `localhost` | 数据库主机 |
| `DB_PORT` | 否 | `3306` | 数据库端口 |
| `DB_NAME` | 否 | `playwright_ai_platform` | 数据库名 |
| `DB_USER` | 否 | `playwright_ai` | 数据库用户 |
| `DB_PASSWORD` | 否 | `playwright_ai123` | 数据库密码 |
| `MYSQL_ROOT_PASSWORD` | 否 | `root123456` | MySQL root 密码（Docker） |
| `PLAYWRIGHT_PATH` | 否 | `/usr/local/bin/playwright` | Playwright 路径 |
| `BACKEND_PORT` | 否 | `5005` | 后端服务端口 |

## 存储路径

| 目录 | 说明 |
|------|------|
| `storage/playwright_scripts/` | Playwright 测试脚本 |
| `storage/playwright_results/` | Playwright 执行结果 |
| `storage/pytest_scripts/` | Pytest 测试脚本 |
| `storage/pytest_results/` | Pytest 执行结果 |
| `storage/logs/` | 运行日志 |
| `storage/reports/` | 测试报告 |
