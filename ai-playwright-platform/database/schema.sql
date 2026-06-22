-- ============================================================
-- Playwright AI 智能测试平台 - MySQL 数据库设计
-- 版本: 1.0.0
-- 字符集: utf8mb4
-- ============================================================

-- 创建数据库
CREATE DATABASE IF NOT EXISTS playwright_ai_platform 
    DEFAULT CHARACTER SET utf8mb4 
    DEFAULT COLLATE utf8mb4_unicode_ci;

USE playwright_ai_platform;

-- ============================================================
-- 1. 系统配置表 (system_configs)
-- ============================================================
CREATE TABLE IF NOT EXISTS system_configs (
    id              BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    config_key      VARCHAR(100) NOT NULL COMMENT '配置项键名',
    config_value    TEXT COMMENT '配置项值',
    config_type     VARCHAR(20) DEFAULT 'string' COMMENT '值类型: string/int/bool/json',
    category        VARCHAR(50) DEFAULT 'general' COMMENT '配置分类',
    description     VARCHAR(255) COMMENT '配置说明',
    is_encrypted    TINYINT(1) DEFAULT 0 COMMENT '是否加密存储',
    is_editable     TINYINT(1) DEFAULT 1 COMMENT '是否可编辑',
    created_at      DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at      DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY uk_config_key (config_key),
    INDEX idx_category (category)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='系统配置表';

-- ============================================================
-- 2. 用户表 (users)
-- ============================================================
CREATE TABLE IF NOT EXISTS users (
    id              BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    username        VARCHAR(50) NOT NULL COMMENT '用户名',
    password_hash   VARCHAR(255) NOT NULL COMMENT '密码哈希',
    email           VARCHAR(100) COMMENT '邮箱',
    phone           VARCHAR(20) COMMENT '手机号',
    department      VARCHAR(50) COMMENT '部门/团队',
    description     VARCHAR(255) COMMENT '用户备注',
    role            VARCHAR(30) DEFAULT 'test_engineer' COMMENT '角色: system_admin/test_architect/test_engineer',
    status          TINYINT(1) DEFAULT 1 COMMENT '状态: 1启用 0禁用',
    last_login_at   DATETIME COMMENT '最后登录时间',
    last_login_ip   VARCHAR(50) COMMENT '最后登录IP',
    created_at      DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at      DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY uk_username (username),
    INDEX idx_role (role),
    INDEX idx_status (status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='用户表';

-- ============================================================
-- 3. Playwright 脚本表 (playwright_scripts)
-- ============================================================
CREATE TABLE IF NOT EXISTS playwright_scripts (
    id              BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    script_id       VARCHAR(64) NOT NULL COMMENT '脚本唯一标识(UUID)',
    name            VARCHAR(255) NOT NULL COMMENT '脚本名称',
    description     TEXT COMMENT '脚本描述',
    content         TEXT COMMENT '脚本内容',
    file_path       VARCHAR(500) COMMENT '文件路径',
    file_size       BIGINT UNSIGNED DEFAULT 0 COMMENT '文件大小(字节)',
    requirement     TEXT COMMENT '生成需求',
    model_used      VARCHAR(100) DEFAULT 'deepseek-v4-pro' COMMENT '使用的AI模型',
    generation_time INT DEFAULT 0 COMMENT '生成耗时(毫秒)',
    status          VARCHAR(20) DEFAULT 'active' COMMENT '状态: active/archived/deleted',
    tags            TEXT COMMENT '标签JSON',
    project_id      VARCHAR(64) DEFAULT NULL COMMENT '所属项目 (NULL=向后兼容)',
    version_count   INT DEFAULT 0 COMMENT '版本数量',
    browser         VARCHAR(20) DEFAULT 'chromium' COMMENT '浏览器: chromium/firefox/webkit',
    headless        TINYINT(1) DEFAULT 1 COMMENT '是否无头模式',
    viewport        VARCHAR(20) DEFAULT '1280x720' COMMENT '视口尺寸 WxH',
    timeout         INT DEFAULT 30000 COMMENT '超时(毫秒)',
    test_type       VARCHAR(20) DEFAULT 'ui' COMMENT '测试类型: ui/api/e2e',
    result_path     VARCHAR(500) COMMENT '结果报告路径',
    duration        INT DEFAULT 0 COMMENT '执行耗时(秒)',
    last_result     TEXT COMMENT '最后执行结果摘要',
    last_run_at     DATETIME COMMENT '最后执行时间',
    created_by      BIGINT UNSIGNED COMMENT '创建用户ID',
    created_at      DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at      DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY uk_script_id (script_id),
    INDEX idx_name (name),
    INDEX idx_status (status),
    INDEX idx_project_id (project_id),
    INDEX idx_created_at (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='Playwright脚本表';

-- ============================================================
-- 4. Pytest 脚本表 (pytest_scripts)
-- ============================================================
CREATE TABLE IF NOT EXISTS pytest_scripts (
    id              BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    script_id       VARCHAR(64) NOT NULL COMMENT '脚本唯一标识(UUID)',
    name            VARCHAR(255) NOT NULL COMMENT '脚本名称',
    description     TEXT COMMENT '脚本描述',
    content         TEXT COMMENT '测试代码内容',
    script_path     VARCHAR(500) COMMENT '脚本保存路径',
    status          VARCHAR(20) DEFAULT 'generated' COMMENT '状态',
    project_id      VARCHAR(64) DEFAULT NULL COMMENT '所属项目 (NULL=向后兼容)',
    version_count   INT DEFAULT 0 COMMENT '版本数量',
    result_path     VARCHAR(500) COMMENT '结果文件路径',
    result_content  TEXT COMMENT '结果内容',
    model_used      VARCHAR(100) COMMENT '使用的AI模型',
    generation_time INT DEFAULT 0 COMMENT '生成耗时(毫秒)',
    execution_time  INT DEFAULT 0 COMMENT '执行耗时(秒)',
    pytest_args     VARCHAR(500) COMMENT 'pytest 参数',
    duration        INT DEFAULT 0 COMMENT '执行耗时(秒)',
    created_by      BIGINT UNSIGNED COMMENT '创建用户ID',
    created_at      DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at      DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY uk_script_id (script_id),
    INDEX idx_name (name),
    INDEX idx_status (status),
    INDEX idx_project_id (project_id),
    INDEX idx_created_at (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='Pytest脚本表';

-- ============================================================
-- 5. 操作日志表 (operation_logs)
-- ============================================================
CREATE TABLE IF NOT EXISTS operation_logs (
    id              BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    log_id          VARCHAR(64) NOT NULL COMMENT '日志唯一标识',
    operation_type  VARCHAR(50) NOT NULL COMMENT '操作类型',
    operation_desc  VARCHAR(255) COMMENT '操作描述',
    target_type     VARCHAR(50) COMMENT '对象类型',
    target_id       VARCHAR(64) COMMENT '对象ID',
    status          VARCHAR(20) DEFAULT 'success' COMMENT '状态: success/failed',
    error_message   TEXT COMMENT '错误信息',
    request_ip      VARCHAR(50) COMMENT '请求IP',
    request_method  VARCHAR(10) COMMENT 'HTTP方法',
    request_path    VARCHAR(255) COMMENT '请求路径',
    request_params  TEXT COMMENT '请求参数JSON',
    response_data   TEXT COMMENT '响应数据JSON',
    execution_time  INT DEFAULT 0 COMMENT '执行耗时(毫秒)',
    user_id         BIGINT UNSIGNED COMMENT '操作用户ID',
    username        VARCHAR(50) COMMENT '操作用户名',
    created_at      DATETIME DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uk_log_id (log_id),
    INDEX idx_operation_type (operation_type),
    INDEX idx_target_type (target_type),
    INDEX idx_status (status),
    INDEX idx_user_id (user_id),
    INDEX idx_created_at (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='操作日志表';

-- ============================================================
-- 6. Prompt 模板表 (prompt_templates)
-- ============================================================
CREATE TABLE IF NOT EXISTS prompt_templates (
    id              BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    name            VARCHAR(100) NOT NULL COMMENT '模板名称',
    category        VARCHAR(50) NOT NULL COMMENT '分类',
    content         TEXT NOT NULL COMMENT 'Prompt 内容',
    description     VARCHAR(255) COMMENT '描述',
    is_default      TINYINT(1) DEFAULT 0 COMMENT '内置默认',
    is_active       TINYINT(1) DEFAULT 1 COMMENT '启用',
    created_by      BIGINT UNSIGNED DEFAULT NULL COMMENT '创建者ID',
    fixes           TEXT COMMENT 'AI修复记录',
    created_at      DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at      DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_category (category),
    INDEX idx_is_default (is_default)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='Prompt模板表';

-- ============================================================
-- 7. 脚本生成历史表 (script_generation_history)
-- ============================================================
CREATE TABLE IF NOT EXISTS script_generation_history (
    id              BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    script_id       VARCHAR(64) NOT NULL COMMENT '脚本唯一标识',
    name            VARCHAR(255) NOT NULL COMMENT '脚本名称',
    requirement     VARCHAR(255) COMMENT '生成需求摘要',
    model_used      VARCHAR(100) DEFAULT 'deepseek-v4-pro' COMMENT 'AI 模型',
    file_size       BIGINT UNSIGNED DEFAULT 0 COMMENT '文件大小字节',
    generation_time INT DEFAULT 0 COMMENT '生成耗时 ms',
    status          VARCHAR(20) DEFAULT 'success' COMMENT '状态: success/failed',
    error_message   TEXT COMMENT '错误信息',
    created_at      DATETIME DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_script_id (script_id),
    INDEX idx_status (status),
    INDEX idx_created_at (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='脚本生成历史表';

-- ============================================================
-- 8. 角色表 (roles)
-- ============================================================
CREATE TABLE IF NOT EXISTS roles (
    id              BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    role_code       VARCHAR(30) NOT NULL COMMENT '角色代码',
    role_name       VARCHAR(50) NOT NULL COMMENT '角色中文名称',
    description     VARCHAR(255) COMMENT '角色描述',
    is_active       TINYINT(1) DEFAULT 1 COMMENT '是否启用',
    created_at      DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at      DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY uk_role_code (role_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='角色表';

-- ============================================================
-- 9. 权限表 (permissions)
-- ============================================================
CREATE TABLE IF NOT EXISTS permissions (
    id              BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    permission_code VARCHAR(50) NOT NULL COMMENT '权限代码',
    permission_name VARCHAR(100) NOT NULL COMMENT '权限名称',
    menu_path       VARCHAR(100) COMMENT '对应的侧边栏路径',
    description     VARCHAR(255) COMMENT '描述',
    created_at      DATETIME DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uk_permission_code (permission_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='权限表';

-- ============================================================
-- 10. 角色权限关联表 (role_permissions)
-- ============================================================
CREATE TABLE IF NOT EXISTS role_permissions (
    id              BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    role_id         BIGINT UNSIGNED NOT NULL COMMENT '角色ID',
    permission_id   BIGINT UNSIGNED NOT NULL COMMENT '权限ID',
    created_at      DATETIME DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uk_role_permission (role_id, permission_id),
    FOREIGN KEY (role_id) REFERENCES roles(id) ON DELETE CASCADE,
    FOREIGN KEY (permission_id) REFERENCES permissions(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='角色权限关联表';

-- ============================================================
-- 11. 用户操作日志表 (user_logs)
-- ============================================================
CREATE TABLE IF NOT EXISTS user_logs (
    id              BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    user_id         BIGINT UNSIGNED COMMENT '操作用户ID',
    username        VARCHAR(50) COMMENT '操作用户名',
    action          VARCHAR(50) NOT NULL COMMENT '操作类型',
    target_type     VARCHAR(30) COMMENT '目标对象类型',
    target_id       BIGINT UNSIGNED COMMENT '目标对象ID',
    detail          TEXT COMMENT '操作详情',
    ip_address      VARCHAR(50) COMMENT '操作IP',
    status          VARCHAR(20) DEFAULT 'success' COMMENT 'success/failed',
    created_at      DATETIME DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_user_id (user_id),
    INDEX idx_action (action),
    INDEX idx_created_at (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='用户操作日志表';

-- ============================================================
-- 12. 对话表 (conversations)
-- ============================================================
CREATE TABLE IF NOT EXISTS conversations (
    id              BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    conversation_id VARCHAR(64) NOT NULL COMMENT '对话唯一标识(UUID)',
    title           VARCHAR(255) COMMENT '对话标题',
    service_type    VARCHAR(30) DEFAULT 'playwright' COMMENT '服务类型: jmeter/playwright/pytest',
    created_by      BIGINT UNSIGNED COMMENT '创建用户ID',
    created_at      DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at      DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY uk_conversation_id (conversation_id),
    INDEX idx_service_type (service_type),
    INDEX idx_created_by (created_by),
    INDEX idx_created_at (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='对话表';

-- ============================================================
-- 13. 对话消息表 (conversation_messages)
-- ============================================================
CREATE TABLE IF NOT EXISTS conversation_messages (
    id              BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    conversation_id VARCHAR(64) NOT NULL COMMENT '对话ID',
    role            VARCHAR(20) NOT NULL COMMENT '角色: user/assistant/system',
    content         TEXT NOT NULL COMMENT '消息内容',
    model_used      VARCHAR(100) COMMENT '使用的AI模型',
    tokens_used     INT DEFAULT 0 COMMENT '消耗token数',
    created_at      DATETIME DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_conversation_id (conversation_id),
    INDEX idx_created_at (created_at),
    FOREIGN KEY (conversation_id) REFERENCES conversations(conversation_id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='对话消息表';

-- ============================================================
-- 14. AI 响应日志表 (ai_response_logs)
-- ============================================================
CREATE TABLE IF NOT EXISTS ai_response_logs (
    id              BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    platform        VARCHAR(32) NOT NULL COMMENT '平台: playwright|batch',
    req_type        VARCHAR(32) NOT NULL COMMENT '请求类型: generate|batch_generate',
    req_id          VARCHAR(64) NOT NULL COMMENT '关联ID: script_id/batch_id',
    req_prompt      TEXT COMMENT '发送给 AI 的原始 prompt',
    resp_content    LONGBLOB COMMENT 'AI 返回的原始内容',
    model           VARCHAR(64) COMMENT '使用的 AI 模型',
    duration_ms     INT COMMENT '请求耗时(毫秒)',
    created_by      VARCHAR(50) COMMENT '创建用户名称',
    template_name   VARCHAR(100) COMMENT '使用的模板名称',
    script_name     VARCHAR(255) COMMENT '生成的脚本名称',
    status          VARCHAR(20) COMMENT '状态: success/failed',
    error_message   TEXT COMMENT '失败原因',
    created_at      DATETIME DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_platform (platform),
    INDEX idx_req_type (req_type),
    INDEX idx_req_id (req_id),
    INDEX idx_created_at (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='AI响应日志表';

-- ============================================================
-- 15. 批量执行任务表 (batch_jobs)
-- ============================================================
CREATE TABLE IF NOT EXISTS batch_jobs (
    id              VARCHAR(64) NOT NULL COMMENT 'batch_id',
    name            VARCHAR(255) COMMENT '批量任务名称',
    status          VARCHAR(20) DEFAULT 'pending' COMMENT '状态: pending/running/completed/stopped/failed',
    CONSTRAINT chk_batch_job_status CHECK (status IN ('pending','running','completed','stopped','failed')),
    total           INT DEFAULT 0,
    current         INT DEFAULT 0,
    results_json    TEXT COMMENT 'JSON results',
    scripts_json    TEXT COMMENT 'JSON script_ids',
    last_heartbeat  DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '最后心跳时间',
    created_at      DATETIME DEFAULT CURRENT_TIMESTAMP,
    created_by      BIGINT UNSIGNED COMMENT '创建用户 ID',
    PRIMARY KEY (id),
    INDEX idx_status (status),
    INDEX idx_created_at (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='批量执行任务表';

-- ============================================================
-- Playwright 执行任务表 (playwright_tasks)
-- ============================================================
CREATE TABLE IF NOT EXISTS playwright_tasks (
    id              BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    task_id         VARCHAR(64) NOT NULL COMMENT '任务唯一标识',
    task_name       VARCHAR(255) NOT NULL COMMENT '任务名称',
    script_id       VARCHAR(64) NOT NULL COMMENT '关联脚本ID',
    status          VARCHAR(20) DEFAULT 'pending' COMMENT '状态: pending/running/completed/failed/error/timeout/stopped/stalled',
    CONSTRAINT chk_playwright_task_status_v2 CHECK (status IN ('pending','running','completed','failed','error','timeout','stopped','stalled')),

    progress        INT DEFAULT 0 COMMENT '进度%',
    message         VARCHAR(500) COMMENT '状态消息',
    error_type      VARCHAR(50) DEFAULT NULL COMMENT '错误类型: browser_crash/selector_timeout/page_crash/dependency/other',
    suite_id        VARCHAR(64) DEFAULT NULL COMMENT '关联套件ID (NULL=单脚本执行)',
    environment_id  BIGINT UNSIGNED DEFAULT NULL COMMENT '执行环境ID',
    browser         VARCHAR(20) DEFAULT 'chromium',
    headless        TINYINT(1) DEFAULT 1,
    viewport        VARCHAR(20) DEFAULT '1280x720',
    timeout         INT DEFAULT 30000,
    test_type       VARCHAR(20) DEFAULT 'ui',
    result_path     VARCHAR(500) COMMENT '结果报告路径',
    duration        INT DEFAULT 0 COMMENT '执行耗时秒',
    last_result     TEXT COMMENT '执行结果摘要',
    last_run_at     DATETIME COMMENT '执行时间',
    last_heartbeat  DATETIME DEFAULT NULL COMMENT '最后心跳时间（用于判断 stalled）',
    created_by      BIGINT UNSIGNED COMMENT '创建用户ID',
    created_at      DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at      DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY uk_task_id (task_id),
    INDEX idx_script_id (script_id),
    INDEX idx_status (status),
    INDEX idx_suite_id (suite_id),
    INDEX idx_environment_id (environment_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- ============================================================
-- Pytest 执行任务表 (pytest_tasks)
-- ============================================================
CREATE TABLE IF NOT EXISTS pytest_tasks (
    id              BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    task_id         VARCHAR(64) NOT NULL COMMENT '任务唯一标识',
    task_name       VARCHAR(255) NOT NULL COMMENT '任务名称',
    script_id       VARCHAR(64) NOT NULL COMMENT '关联脚本ID',
    status          VARCHAR(20) DEFAULT 'pending' COMMENT '状态: pending/running/completed/failed/error/timeout/stopped/stalled',
    CONSTRAINT chk_pytest_task_status_v2 CHECK (status IN ('pending','running','completed','failed','error','timeout','stopped','stalled')),

    progress        INT DEFAULT 0 COMMENT '进度%',
    message         VARCHAR(500) COMMENT '状态消息',
    error_type      VARCHAR(50) DEFAULT NULL COMMENT '错误类型: import_error/assertion_error/env_error/timeout/other',
    suite_id        VARCHAR(64) DEFAULT NULL COMMENT '关联套件ID (NULL=单脚本执行)',
    environment_id  BIGINT UNSIGNED DEFAULT NULL COMMENT '执行环境ID',
    result_path     VARCHAR(500) COMMENT '结果文件路径',
    result_content  TEXT COMMENT '结果内容',
    duration        INT DEFAULT 0 COMMENT '执行耗时秒',
    pytest_args     VARCHAR(500) COMMENT 'pytest参数',
    last_heartbeat  DATETIME DEFAULT NULL COMMENT '最后心跳时间（用于判断 stalled）',
    created_by      BIGINT UNSIGNED COMMENT '创建用户ID',
    created_at      DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at      DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY uk_task_id (task_id),
    INDEX idx_script_id (script_id),
    INDEX idx_status (status),
    INDEX idx_suite_id (suite_id),
    INDEX idx_environment_id (environment_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 默认工具路径配置
INSERT IGNORE INTO system_configs (config_key, config_value, config_type, category, description) VALUES
('playwright_path', '/usr/local/bin/playwright', 'string', 'playwright', 'Playwright可执行文件路径'),
('pyunit_path', '/usr/local/bin/pytest', 'string', 'pyunit', 'Pytest可执行文件路径');

-- ============================================================
-- V2 扩展：借鉴 JMeter 三层架构与结果独立化（2026-06-19）
-- ============================================================

-- 16. Playwright 任务结果明细表
-- 替代任务表中的 last_result TEXT，支持结构化查询
-- ============================================================
CREATE TABLE IF NOT EXISTS playwright_task_results (
    id              BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    task_id         VARCHAR(64) NOT NULL COMMENT '关联任务ID',
    result_type     VARCHAR(20) DEFAULT 'summary' COMMENT '结果类型: summary/step/suite',
    label           VARCHAR(255) COMMENT '步骤/采样器名称',
    status          VARCHAR(20) DEFAULT 'passed' COMMENT 'passed/failed/skipped/error',
    duration_ms     INT DEFAULT 0 COMMENT '耗时毫秒',
    retry_count     INT DEFAULT 0 COMMENT '重试次数',
    screenshot_path VARCHAR(500) COMMENT '截图路径',
    trace_path      VARCHAR(500) COMMENT 'Trace 文件路径',
    video_path      VARCHAR(500) COMMENT '视频路径',
    error_message   TEXT COMMENT '错误信息',
    error_type      VARCHAR(50) COMMENT '错误类型',
    extra_json      JSON COMMENT '扩展信息（断言、变量、网络请求等）',
    created_at      DATETIME DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uk_task_label (task_id, label),
    INDEX idx_task_id (task_id),
    INDEX idx_status (status),
    INDEX idx_created_at (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='Playwright 任务结果明细表';

-- 17. Pytest 任务结果明细表
-- ============================================================
CREATE TABLE IF NOT EXISTS pytest_task_results (
    id              BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    task_id         VARCHAR(64) NOT NULL COMMENT '关联任务ID',
    result_type     VARCHAR(20) DEFAULT 'summary' COMMENT '结果类型: summary/testcase/setup/teardown',
    test_case       VARCHAR(255) COMMENT '测试用例名称',
    status          VARCHAR(20) DEFAULT 'passed' COMMENT 'passed/failed/skipped/error/xpassed/xfailed',
    duration_ms     INT DEFAULT 0 COMMENT '耗时毫秒',
    stdout          TEXT COMMENT '标准输出',
    stderr          TEXT COMMENT '标准错误',
    error_message   TEXT COMMENT '错误信息',
    error_type      VARCHAR(50) COMMENT '错误类型',
    extra_json      JSON COMMENT '扩展信息（fixture、参数化等）',
    created_at      DATETIME DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uk_task_testcase (task_id, test_case),
    INDEX idx_task_id (task_id),
    INDEX idx_status (status),
    INDEX idx_created_at (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='Pytest 任务结果明细表';

-- 18. 脚本分析表（借鉴 JMeter）
-- ============================================================
CREATE TABLE IF NOT EXISTS script_analysis (
    id              BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    analysis_id     VARCHAR(64) NOT NULL COMMENT '分析唯一标识(UUID)',
    script_id       VARCHAR(64) NOT NULL COMMENT '关联脚本ID',
    script_name     VARCHAR(255) COMMENT '脚本名称快照',
    script_type     VARCHAR(20) DEFAULT 'playwright' COMMENT '脚本类型: playwright/pytest',
    analysis_type   VARCHAR(30) NOT NULL COMMENT '分析类型: selector/timeout/wait_strategy/flakiness/optimization/security',
    result_summary  TEXT COMMENT '分析摘要',
    result_detail   LONGTEXT COMMENT '详细分析结果',
    suggestions     JSON COMMENT '建议列表',
    risk_items      JSON COMMENT '风险项列表',
    model_used      VARCHAR(100) DEFAULT 'deepseek-v4-pro' COMMENT '使用的AI模型',
    analysis_time   INT DEFAULT 0 COMMENT '分析耗时毫秒',
    created_by      BIGINT UNSIGNED COMMENT '创建用户ID',
    created_at      DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at      DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY uk_analysis_id (analysis_id),
    INDEX idx_script_id (script_id),
    INDEX idx_script_type (script_type),
    INDEX idx_analysis_type (analysis_type),
    INDEX idx_created_at (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='脚本分析记录表';

-- 19. 项目表（L0 基础设施）
-- ============================================================
CREATE TABLE IF NOT EXISTS projects (
    id              BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    project_id      VARCHAR(64) NOT NULL COMMENT '项目唯一标识(UUID)',
    name            VARCHAR(255) NOT NULL COMMENT '项目名称',
    description     TEXT COMMENT '项目描述',
    status          VARCHAR(20) DEFAULT 'active' COMMENT '状态: active/archived/deleted',
    created_by      BIGINT UNSIGNED COMMENT '创建用户ID',
    created_at      DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at      DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY uk_project_id (project_id),
    INDEX idx_name (name),
    INDEX idx_status (status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='项目表';

-- 20. 项目成员表
-- ============================================================
CREATE TABLE IF NOT EXISTS project_members (
    id              BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    project_id      VARCHAR(64) NOT NULL COMMENT '项目ID',
    user_id         BIGINT UNSIGNED NOT NULL COMMENT '用户ID',
    role            VARCHAR(30) DEFAULT 'member' COMMENT '角色: owner/admin/member',
    created_at      DATETIME DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uk_project_user (project_id, user_id),
    INDEX idx_project_id (project_id),
    INDEX idx_user_id (user_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='项目成员表';

-- 21. Playwright 脚本版本表（L1 脚本结构化）
-- ============================================================
CREATE TABLE IF NOT EXISTS playwright_script_versions (
    id              BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    version_id      VARCHAR(64) NOT NULL COMMENT '版本唯一标识(UUID)',
    script_id       VARCHAR(64) NOT NULL COMMENT '关联脚本ID',
    version_number  INT DEFAULT 1 COMMENT '版本号',
    name            VARCHAR(255) NOT NULL COMMENT '版本名称',
    description     TEXT COMMENT '版本描述',
    content         LONGTEXT COMMENT '脚本内容',
    file_path       VARCHAR(500) COMMENT '文件路径',
    file_size       BIGINT UNSIGNED DEFAULT 0,
    model_used      VARCHAR(100) DEFAULT 'deepseek-v4-pro',
    generation_time INT DEFAULT 0,
    created_by      BIGINT UNSIGNED,
    created_at      DATETIME DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uk_version_id (version_id),
    INDEX idx_script_id (script_id),
    INDEX idx_version_number (script_id, version_number)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='Playwright 脚本版本表';

-- 22. Pytest 脚本版本表
-- ============================================================
CREATE TABLE IF NOT EXISTS pytest_script_versions (
    id              BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    version_id      VARCHAR(64) NOT NULL COMMENT '版本唯一标识(UUID)',
    script_id       VARCHAR(64) NOT NULL COMMENT '关联脚本ID',
    version_number  INT DEFAULT 1,
    name            VARCHAR(255) NOT NULL COMMENT '版本名称',
    description     TEXT,
    content         LONGTEXT,
    script_path     VARCHAR(500),
    file_size       BIGINT UNSIGNED DEFAULT 0,
    model_used      VARCHAR(100) DEFAULT 'deepseek-v4-pro',
    generation_time INT DEFAULT 0,
    created_by      BIGINT UNSIGNED,
    created_at      DATETIME DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uk_version_id (version_id),
    INDEX idx_script_id (script_id),
    INDEX idx_version_number (script_id, version_number)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='Pytest 脚本版本表';

-- 23. 测试套件表（L2 编排执行）
-- ============================================================
CREATE TABLE IF NOT EXISTS test_suites (
    id              BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    suite_id        VARCHAR(64) NOT NULL COMMENT '套件唯一标识(UUID)',
    project_id      VARCHAR(64) NOT NULL COMMENT '所属项目ID',
    name            VARCHAR(255) NOT NULL COMMENT '套件名称',
    description     TEXT COMMENT '套件描述',
    status          VARCHAR(20) DEFAULT 'active' COMMENT '状态: active/archived/deleted',
    created_by      BIGINT UNSIGNED,
    created_at      DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at      DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY uk_suite_id (suite_id),
    INDEX idx_project_id (project_id),
    INDEX idx_name (name),
    INDEX idx_status (status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='测试套件表';

-- 24. 套件-脚本关联表
-- ============================================================
CREATE TABLE IF NOT EXISTS suite_scripts (
    id              BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    suite_id        VARCHAR(64) NOT NULL COMMENT '关联套件ID',
    script_id       VARCHAR(64) NOT NULL COMMENT '关联脚本ID',
    script_type     VARCHAR(20) DEFAULT 'playwright' COMMENT 'playwright/pytest',
    execution_order INT DEFAULT 0 COMMENT '执行顺序',
    created_at      DATETIME DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uk_suite_script (suite_id, script_id),
    INDEX idx_suite_id (suite_id),
    INDEX idx_script_id (script_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='套件-脚本关联表';

-- 25. 定时调度任务表
-- ============================================================
CREATE TABLE IF NOT EXISTS scheduled_tasks (
    id              BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    schedule_id     VARCHAR(64) NOT NULL COMMENT '调度唯一标识(UUID)',
    name            VARCHAR(255) NOT NULL COMMENT '调度名称',
    project_id      VARCHAR(64) COMMENT '所属项目ID',
    suite_id        VARCHAR(64) COMMENT '关联套件ID',
    script_id       VARCHAR(64) COMMENT '关联脚本ID',
    script_type     VARCHAR(20) DEFAULT 'playwright' COMMENT 'playwright/pytest',
    cron_expression VARCHAR(100) NOT NULL COMMENT 'Cron 表达式',
    timezone        VARCHAR(50) DEFAULT 'Asia/Shanghai' COMMENT '时区',
    status          VARCHAR(20) DEFAULT 'enabled' COMMENT '状态: enabled/disabled',
    last_run_at     DATETIME COMMENT '上次执行时间',
    next_run_at     DATETIME COMMENT '下次执行时间',
    created_by      BIGINT UNSIGNED,
    created_at      DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at      DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY uk_schedule_id (schedule_id),
    INDEX idx_project_id (project_id),
    INDEX idx_status (status),
    INDEX idx_next_run_at (next_run_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='定时调度任务表';

-- 26. 调度执行记录表
-- ============================================================
CREATE TABLE IF NOT EXISTS task_execution_records (
    id              BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    execution_id    VARCHAR(64) NOT NULL COMMENT '执行记录唯一标识(UUID)',
    schedule_id     VARCHAR(64) NOT NULL COMMENT '关联调度ID',
    task_id         VARCHAR(64) COMMENT '关联任务ID',
    status          VARCHAR(20) DEFAULT 'running' COMMENT '状态: running/success/failed/skipped',
    trigger_time    DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '触发时间',
    completed_at    DATETIME COMMENT '完成时间',
    error_message   TEXT,
    created_at      DATETIME DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uk_execution_id (execution_id),
    INDEX idx_schedule_id (schedule_id),
    INDEX idx_status (status),
    INDEX idx_created_at (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='调度执行记录表';

-- 27. 状态跃迁规则表（数据库层辅助表）
-- 应用层应仍维护 VALID_TRANSITIONS；这里作为第二道防线
-- ============================================================
CREATE TABLE IF NOT EXISTS task_status_transitions (
    from_status VARCHAR(20) NOT NULL,
    to_status   VARCHAR(20) NOT NULL,
    task_type   VARCHAR(20) NOT NULL COMMENT 'playwright/pytest/batch',
    PRIMARY KEY (from_status, to_status, task_type)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='任务状态跃迁规则表';

-- 28. 数据库层触发器：强制状态跃迁规则
-- ============================================================
DELIMITER //
DROP TRIGGER IF EXISTS trg_playwright_task_transition//
CREATE TRIGGER trg_playwright_task_transition
BEFORE UPDATE ON playwright_tasks
FOR EACH ROW
BEGIN
    IF OLD.status <> NEW.status THEN
        IF NOT EXISTS (
            SELECT 1 FROM task_status_transitions
            WHERE from_status = OLD.status
              AND to_status = NEW.status
              AND task_type = 'playwright'
        ) THEN
            SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = CONCAT('Invalid transition from ', OLD.status, ' to ', NEW.status, ' for playwright_tasks');
        END IF;
    END IF;
END//

DROP TRIGGER IF EXISTS trg_pytest_task_transition//
CREATE TRIGGER trg_pytest_task_transition
BEFORE UPDATE ON pytest_tasks
FOR EACH ROW
BEGIN
    IF OLD.status <> NEW.status THEN
        IF NOT EXISTS (
            SELECT 1 FROM task_status_transitions
            WHERE from_status = OLD.status
              AND to_status = NEW.status
              AND task_type = 'pytest'
        ) THEN
            SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = CONCAT('Invalid transition from ', OLD.status, ' to ', NEW.status, ' for pytest_tasks');
        END IF;
    END IF;
END//
DELIMITER ;

-- 29. 初始化状态跃迁规则
-- ============================================================
INSERT INTO task_status_transitions (from_status, to_status, task_type) VALUES
('pending','running','playwright'),('pending','stopped','playwright'),('pending','stalled','playwright'),
('running','completed','playwright'),('running','failed','playwright'),('running','error','playwright'),
('running','timeout','playwright'),('running','stopped','playwright'),('running','stalled','playwright'),
('stalled','running','playwright'),('stalled','failed','playwright'),('stalled','stopped','playwright'),
('failed','pending','playwright'),('error','pending','playwright'),('timeout','pending','playwright'),
('completed','pending','playwright'),('stopped','pending','playwright'),
('pending','running','pytest'),('pending','stopped','pytest'),('pending','stalled','pytest'),
('running','completed','pytest'),('running','failed','pytest'),('running','error','pytest'),
('running','timeout','pytest'),('running','stopped','pytest'),('running','stalled','pytest'),
('stalled','running','pytest'),('stalled','failed','pytest'),('stalled','stopped','pytest'),
('failed','pending','pytest'),('error','pending','pytest'),('timeout','pending','pytest'),
('completed','pending','pytest'),('stopped','pending','pytest')
ON DUPLICATE KEY UPDATE task_type = task_type;