# AI-JMeter 性能测试平台

## 项目简介

AI-JMeter 性能测试平台是一个基于 AI 的 JMeter 性能测试自动化管理系统。通过集成大语言模型，实现 JMeter 测试脚本的智能生成、管理、执行与报告分析，同时内置 Nmap 安全扫描能力，为性能测试和安全扫描提供一站式解决方案。

## 技术栈

| 层级 | 技术 |
|------|------|
| 后端 | Python 3, Flask, SQLAlchemy |
| 前端 | React, Vite, Ant Design |
| 数据库 | MySQL 8.0 |
| 容器化 | Docker, Docker Compose |
| AI | OpenAI API / 兼容接口 (DeepSeek, 通义千问等) |
| 测试引擎 | JMeter 5.6.3, Nmap |
| 反向代理 | Nginx |

## 目录结构

```
ai-jmeter-platform/
├── backend/                    # Flask 后端
│   ├── api/                    # REST API 路由
│   │   ├── analyze.py          # AI 分析接口
│   │   ├── auth.py             # 认证接口
│   │   ├── chat.py             # 聊天接口
│   │   ├── config.py           # 配置管理接口
│   │   ├── dashboard.py        # 仪表盘接口
│   │   ├── data.py             # 测试数据接口
│   │   ├── execute.py          # JMter 执行接口
│   │   ├── health.py           # 健康检查
│   │   ├── log.py              # 日志接口
│   │   ├── nmap.py             # Nmap 扫描接口
│   │   ├── prompt.py           # Prompt 模板接口
│   │   ├── report.py           # 报告接口
│   │   ├── script.py           # 脚本管理接口
│   │   ├── script_templates.py # 脚本模板接口
│   │   └── user.py             # 用户管理接口
│   ├── services/               # 业务服务层
│   │   ├── ai_service.py       # AI 服务
│   │   ├── openai_service.py   # OpenAI 客户端
│   │   ├── report_service.py   # 报告生成服务
│   │   └── script_generator.py # 脚本生成器
│   ├── utils/                  # 工具函数
│   ├── tests/                  # 单元测试
│   ├── app.py                  # Flask 应用入口
│   ├── config.py               # 配置管理
│   ├── models.py               # 数据模型
│   ├── Dockerfile              # 后端 Docker 镜像
│   └── requirements.txt        # Python 依赖
├── frontend/                   # React 前端
│   ├── src/
│   │   ├── components/         # 通用组件
│   │   ├── hooks/              # 自定义 Hooks
│   │   ├── i18n/               # 国际化 (en/zh)
│   │   ├── pages/              # 页面组件
│   │   │   ├── Dashboard.jsx   # 仪表盘
│   │   │   ├── Login.jsx       # 登录页
│   │   │   ├── PromptManager.jsx # Prompt 管理
│   │   │   ├── Reports.jsx     # 报告中心
│   │   │   ├── Settings.jsx    # 系统设置
│   │   │   ├── TestData.jsx    # 测试数据
│   │   │   ├── TestLab.jsx     # 测试实验室
│   │   │   └── UserManage.jsx  # 用户管理
│   │   └── services/           # API 服务
│   ├── Dockerfile              # 前端 Docker 镜像
│   └── nginx.conf              # Nginx 配置
├── database/                   # 数据库脚本
│   ├── schema.sql              # 建表脚本
│   └── schema_v2.sql           # v2 版本建表脚本
├── migrations/                 # 数据库迁移
├── storage/                    # 持久化存储
│   ├── scripts/                # JMeter 脚本
│   ├── reports/                # 测试报告
│   ├── nmap_reports/           # Nmap 报告
│   └── logs/                   # 日志文件
├── docs/                       # 项目文档
├── docker-compose.yml          # Docker 编排
├── .env.example                # 环境变量示例
└── .env.docker                 # Docker 环境变量
```

## 核心功能

- **JMeter 脚本智能生成**：根据自然语言描述自动生成 JMeter 5.6.3 测试计划 XML 脚本
- **脚本管理与版本控制**：上传、编辑、保存、版本管理 JMX 脚本
- **性能测试执行**：通过 JMeter CLI 执行性能测试，支持单接口和多接口场景
- **Nmap 安全扫描集成**：内置 Nmap 扫描脚本管理、执行与报告功能
- **AI 辅助分析**：基于大模型分析测试结果，提供优化建议
- **测试报告生成**：自动化测试报告生成与可视化展示
- **用户与权限管理**：多用户角色管理与访问控制
- **Prompt 模板管理**：可定制的 AI Prompt 模板系统

## 快速开始

### 前置条件

- Docker & Docker Compose
- OpenAI API Key（或兼容的 API 端点）
- 宿主机已安装 JMeter（本地运行模式）

### Docker 部署（推荐）

```bash
# 1. 复制环境变量配置
cp .env.example .env

# 2. 编辑 .env 文件，填入必要的配置
# 必须设置: OPENAI_API_KEY

# 3. 启动服务
docker-compose up -d

# 4. 访问前端
# http://localhost:3001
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

## 环境变量说明

| 变量名 | 必填 | 默认值 | 说明 |
|--------|------|--------|------|
| `OPENAI_API_KEY` | 是 | - | OpenAI API 密钥（或兼容服务的 API Key） |
| `OPENAI_BASE_URL` | 否 | `https://dashscope.aliyuncs.com/compatible-mode/v1` | API 端点地址 |
| `MODEL` | 否 | `deepseek-v4-pro` | 使用的 AI 模型名称 |
| `SECRET_KEY` | 否 | `jmeter-ai-platform-secret-key-2026` | Flask 密钥 |
| `FLASK_ENV` | 否 | `production` | Flask 运行环境 |
| `DB_HOST` | 否 | `localhost` | 数据库主机 |
| `DB_PORT` | 否 | `3306` | 数据库端口 |
| `DB_NAME` | 否 | `jmeter_ai_platform` | 数据库名 |
| `DB_USER` | 否 | `jmeter_ai` | 数据库用户 |
| `DB_PASSWORD` | 否 | `jmeter_ai123` | 数据库密码 |
| `MYSQL_ROOT_PASSWORD` | 否 | `root123456` | MySQL root 密码（Docker） |
| `JMETER_PATH` | 否 | `/usr/local/jmeter/bin/jmeter` | JMeter 可执行文件路径 |
| `NMAP_PATH` | 否 | `/usr/bin/nmap` | Nmap 可执行文件路径 |
| `BACKEND_PORT` | 否 | `5000` | 后端服务端口 |
