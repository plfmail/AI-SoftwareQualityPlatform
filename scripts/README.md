# 共享脚本目录

## 项目简介

共享脚本目录存放 AI 质量平台的部署与运维自动化脚本。提供前端应用的快速构建与 Docker 容器部署能力。

## 目录结构

```
scripts/
└── deploy-frontend.ps1   # 前端自动部署脚本 (PowerShell)
```

## 脚本说明

### deploy-frontend.ps1

前端自动部署脚本，支持将 Playwright 和 JMeter 两个平台的前端构建产物自动部署到对应的 Docker 容器中。

**功能：**
- 构建前端项目（`npm run build`）
- 将构建产物复制到 Docker 容器内
- 重载 Nginx 使新版本生效

**用法：**

```powershell
# 部署所有平台前端
.\scripts\deploy-frontend.ps1 -Target all

# 仅部署 Playwright 平台
.\scripts\deploy-frontend.ps1 -Target playwright

# 仅部署 JMeter 平台
.\scripts\deploy-frontend.ps1 -Target jmeter
```

**前置条件：**
- Docker Desktop 已安装并运行
- 目标容器（`ai_jmeter_frontend` / `ai_playwright_frontend`）已启动
- 项目前端目录中已安装 npm 依赖
