# 共享数据文件

## 项目简介

共享数据文件模块存放 AI 质量平台各子系统的初始化 Prompt 模板数据。这些 JSON 文件定义了各测试平台的 AI Prompt 预设内容，用于系统首次启动时初始化数据库中的 Prompt 模板。

## 目录结构

```
data/
├── init_prompts_jmeter.json      # JMeter 平台的初始化 Prompt 模板
└── init_prompts_playwright.json  # Playwright 平台的初始化 Prompt 模板
```

## 数据文件说明

### init_prompts_jmeter.json

JMeter 性能测试平台的 AI Prompt 模板定义，包含：

| 类别 | 说明 |
|------|------|
| `jmeter_single` | 单接口脚本生成模板（5 步标准模板） |
| `jmeter_multi` | 多接口场景脚本生成模板 |
| `jmeter_analyze` | 测试结果分析模板 |

### init_prompts_playwright.json

Playwright 浏览器自动化测试平台的 AI Prompt 模板定义。

## 数据格式

每个 Prompt 模板包含以下字段：

```json
{
  "name": "模板名称",
  "category": "分类标识",
  "description": "模板描述",
  "content": "Prompt 正文内容（支持 {requirement} 等占位符）",
  "is_default": true
}
```

## 使用方式

这些文件被各平台的初始化脚本读取，在首次启动或数据库初始化时自动导入 Prompt 模板。
