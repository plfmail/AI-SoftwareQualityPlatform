-- ============================================================
-- JMeter AI 智能测试平台 - MySQL 数据库设计
-- 版本: 1.0.0
-- 字符集: utf8mb4
-- ============================================================

-- 创建数据库
CREATE DATABASE IF NOT EXISTS jmeter_ai_platform 
    DEFAULT CHARACTER SET utf8mb4 
    DEFAULT COLLATE utf8mb4_unicode_ci;

USE jmeter_ai_platform;

-- ============================================================
-- 1. 系统配置表 (system_configs)
-- 存储全局系统配置，包括 OpenAI、JMeter 等配置
-- ============================================================
CREATE TABLE IF NOT EXISTS system_configs (
    id              BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    config_key      VARCHAR(100) NOT NULL COMMENT '配置项键名',
    config_value    TEXT COMMENT '配置项值',
    config_type     VARCHAR(20) DEFAULT 'string' COMMENT '值类型: string/int/bool/json',
    category        VARCHAR(50) DEFAULT 'general' COMMENT '配置分类: openai/jmeter/system/advanced',
    description     VARCHAR(255) COMMENT '配置说明',
    is_encrypted    TINYINT(1) DEFAULT 0 COMMENT '是否加密存储(如API Key)',
    is_editable     TINYINT(1) DEFAULT 1 COMMENT '是否可编辑',
    created_at      DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at      DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY uk_config_key (config_key),
    INDEX idx_category (category)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='系统配置表';

-- ============================================================
-- 2. 用户表 (users)
-- 支持多用户管理（预留）
-- ============================================================
CREATE TABLE IF NOT EXISTS users (
    id              BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    username        VARCHAR(50) NOT NULL COMMENT '用户名',
    password_hash   VARCHAR(255) NOT NULL COMMENT '密码哈希',
    email           VARCHAR(100) COMMENT '邮箱',
    phone           VARCHAR(20) DEFAULT NULL COMMENT '手机号',
    department      VARCHAR(50) DEFAULT NULL COMMENT '部门/团队',
    description     VARCHAR(255) DEFAULT NULL COMMENT '用户备注',
    role            VARCHAR(30) DEFAULT 'test_engineer' COMMENT '角色: system_admin/test_architect/test_engineer',
    status          TINYINT(1) DEFAULT 1 COMMENT '状态: 1启用 0禁用',
    last_login_at   DATETIME COMMENT '最后登录时间',
    last_login_ip   VARCHAR(50) DEFAULT NULL COMMENT '最后登录IP',
    created_at      DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at      DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY uk_username (username),
    INDEX idx_role (role),
    INDEX idx_status (status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='用户表';

-- ============================================================
-- 3. JMeter 脚本表 (jmeter_scripts)
-- 存储 AI 生成的 JMeter 测试脚本
-- ============================================================
CREATE TABLE IF NOT EXISTS jmeter_scripts (
    id              BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    script_id       VARCHAR(64) NOT NULL COMMENT '脚本唯一标识(UUID)',
    name            VARCHAR(255) NOT NULL COMMENT '脚本名称',
    description     TEXT COMMENT '脚本描述/需求原文',
    content         LONGTEXT COMMENT '脚本XML内容',
    file_path       VARCHAR(500) COMMENT '脚本文件存储路径',
    file_size       BIGINT UNSIGNED DEFAULT 0 COMMENT '文件大小(字节)',
    requirement     TEXT COMMENT '生成需求描述',
    model_used      VARCHAR(100) DEFAULT 'deepseek-v4-pro' COMMENT '使用的AI模型',
    generation_time INT DEFAULT 0 COMMENT '生成耗时(毫秒)',
    status          VARCHAR(20) DEFAULT 'active' COMMENT '状态: active/archived/deleted',
    tags            JSON COMMENT '标签数组',
    created_by      BIGINT UNSIGNED COMMENT '创建用户ID',
    created_at      DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at      DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY uk_script_id (script_id),
    INDEX idx_name (name),
    INDEX idx_status (status),
    INDEX idx_created_at (created_at),
    FULLTEXT INDEX ft_content (content) WITH PARSER ngram
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='JMeter脚本表';

-- ============================================================
-- 4. 测试任务表 (test_tasks)
-- 存储性能测试执行记录
-- ============================================================
CREATE TABLE IF NOT EXISTS test_tasks (
    id              BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    task_id         VARCHAR(64) NOT NULL COMMENT '任务唯一标识(UUID)',
    task_name       VARCHAR(255) NOT NULL COMMENT '任务名称',
    script_id       VARCHAR(64) NOT NULL COMMENT '关联脚本ID',
    script_name     VARCHAR(255) COMMENT '脚本名称快照',
    jmeter_path     VARCHAR(500) COMMENT 'JMeter执行路径',
    status          VARCHAR(20) DEFAULT 'pending' COMMENT '状态: pending/validating/running/analyzing/reporting/completed/failed/error/stopped/stalled',
    CONSTRAINT chk_test_task_status CHECK (status IN ('pending','validating','running','analyzing','reporting','completed','failed','error','stopped','stalled')),
    progress        INT DEFAULT 0 COMMENT '进度百分比(0-100)',
    message         VARCHAR(500) COMMENT '当前状态消息',

    -- 执行参数
    thread_count    INT DEFAULT 1 COMMENT '线程数',
    duration        INT DEFAULT 0 COMMENT '持续时间(秒)',
    ramp_up         INT DEFAULT 0 COMMENT '启动时间(秒)',

    -- 执行结果
    start_time      DATETIME COMMENT '开始执行时间',
    end_time        DATETIME COMMENT '结束时间',
    total_duration  INT DEFAULT 0 COMMENT '总耗时(秒)',

    -- 文件路径
    log_file_path   VARCHAR(500) COMMENT 'JMeter日志文件路径',
    csv_file_path   VARCHAR(500) COMMENT 'CSV结果文件路径',
    xml_file_path   VARCHAR(500) COMMENT 'XML指标文件路径',
    report_file_path VARCHAR(500) COMMENT 'HTML报告文件路径',
    jmeter_log_path VARCHAR(500) COMMENT 'JMeter运行日志路径',
    last_heartbeat  DATETIME DEFAULT NULL COMMENT '最后心跳时间',

    -- 错误信息
    error_type      VARCHAR(50) COMMENT '错误类型: jvm_crash/jmx_parse/dependency/timeout/other',
    error_message   TEXT COMMENT '错误详情',

    created_by      BIGINT UNSIGNED COMMENT '创建用户ID',
    created_at      DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at      DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,

    UNIQUE KEY uk_task_id (task_id),
    INDEX idx_script_id (script_id),
    INDEX idx_status (status),
    INDEX idx_created_at (created_at),
    INDEX idx_task_name (task_name)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='测试任务表';

-- ============================================================
-- 5. 性能指标表 (performance_metrics)
-- 存储测试执行后的详细性能指标
-- ============================================================
CREATE TABLE IF NOT EXISTS performance_metrics (
    id              BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    task_id         VARCHAR(64) NOT NULL COMMENT '关联任务ID',
    label           VARCHAR(255) NOT NULL COMMENT '请求标签/名称',

    -- 响应时间指标(ms)
    mean_time       DECIMAL(10,2) COMMENT '平均响应时间',
    median_time     DECIMAL(10,2) COMMENT '中位数响应时间',
    min_time        DECIMAL(10,2) COMMENT '最小响应时间',
    max_time        DECIMAL(10,2) COMMENT '最大响应时间',

    -- 百分位指标
    percentile_90   DECIMAL(10,2) COMMENT '90百分位',
    percentile_95   DECIMAL(10,2) COMMENT '95百分位',
    percentile_99   DECIMAL(10,2) COMMENT '99百分位',

    -- 吞吐量指标
    request_count   BIGINT UNSIGNED DEFAULT 0 COMMENT '请求总数',
    error_count     BIGINT UNSIGNED DEFAULT 0 COMMENT '错误数',
    error_rate      DECIMAL(5,2) DEFAULT 0.00 COMMENT '错误率(%)',
    throughput      DECIMAL(10,2) COMMENT '吞吐量(req/s)',

    -- 带宽指标
    received_kb_sec DECIMAL(10,2) COMMENT '接收带宽(KB/s)',
    sent_kb_sec     DECIMAL(10,2) COMMENT '发送带宽(KB/s)',

    created_at      DATETIME DEFAULT CURRENT_TIMESTAMP,

    INDEX idx_task_id (task_id),
    INDEX idx_label (label),
    INDEX idx_created_at (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='性能指标表';

-- ============================================================
-- 6. 测试报告表 (test_reports)
-- 存储生成的测试报告元数据
-- ============================================================
CREATE TABLE IF NOT EXISTS test_reports (
    id              BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    report_id       VARCHAR(64) NOT NULL COMMENT '报告唯一标识(UUID)',
    task_id         VARCHAR(64) NOT NULL COMMENT '关联任务ID',
    task_name       VARCHAR(255) COMMENT '任务名称快照',

    -- 报告信息
    report_type     VARCHAR(20) DEFAULT 'html' COMMENT '报告类型: html/pdf/xml',
    file_name       VARCHAR(255) COMMENT '文件名',
    file_path       VARCHAR(500) COMMENT '文件存储路径',
    file_size       BIGINT UNSIGNED DEFAULT 0 COMMENT '文件大小(字节)',

    -- AI 分析摘要
    ai_summary      TEXT COMMENT 'AI分析摘要',
    ai_suggestions  JSON COMMENT 'AI优化建议',
    risk_level      VARCHAR(20) DEFAULT 'low' COMMENT '风险等级: low/medium/high/critical',

    -- 报告状态
    status          VARCHAR(20) DEFAULT 'generated' COMMENT '状态: generated/archived/deleted',
    download_count  INT DEFAULT 0 COMMENT '下载次数',
    created_by      BIGINT UNSIGNED COMMENT '创建用户 ID',

    created_at      DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at      DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,

    UNIQUE KEY uk_report_id (report_id),
    INDEX idx_task_id (task_id),
    INDEX idx_status (status),
    INDEX idx_created_at (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='测试报告表';

-- ============================================================
-- 7. 测试数据表 (test_datasets)
-- 存储测试数据文件元数据
-- ============================================================
CREATE TABLE IF NOT EXISTS test_datasets (
    id              BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    data_id         VARCHAR(64) NOT NULL COMMENT '数据唯一标识(UUID)',
    name            VARCHAR(255) NOT NULL COMMENT '数据名称',
    description     TEXT COMMENT '数据描述',
    file_path       VARCHAR(500) COMMENT '文件存储路径',
    file_size       BIGINT UNSIGNED DEFAULT 0 COMMENT '文件大小(字节)',
    row_count       INT DEFAULT 0 COMMENT '数据行数',
    column_count    INT DEFAULT 0 COMMENT '列数',
    column_headers  JSON COMMENT '列头信息',

    -- 生成信息
    generation_type VARCHAR(20) DEFAULT 'manual' COMMENT '生成方式: ai/manual/upload',
    requirement     TEXT COMMENT 'AI生成需求描述',
    model_used      VARCHAR(100) COMMENT '使用的AI模型',

    -- 状态
    status          VARCHAR(20) DEFAULT 'active' COMMENT '状态: active/archived/deleted',
    tags            JSON COMMENT '标签数组',

    created_by      BIGINT UNSIGNED COMMENT '创建用户ID',
    created_at      DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at      DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,

    UNIQUE KEY uk_data_id (data_id),
    INDEX idx_name (name),
    INDEX idx_status (status),
    INDEX idx_generation_type (generation_type),
    INDEX idx_created_at (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='测试数据表';

-- ============================================================
-- 8. 脚本分析记录表 (script_analysis)
-- 存储 AI 脚本分析结果
-- ============================================================
CREATE TABLE IF NOT EXISTS script_analysis (
    id              BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    analysis_id     VARCHAR(64) NOT NULL COMMENT '分析唯一标识(UUID)',
    script_id       VARCHAR(64) NOT NULL COMMENT '关联脚本ID',
    script_name     VARCHAR(255) COMMENT '脚本名称快照',

    -- 分析类型
    analysis_type   VARCHAR(30) NOT NULL COMMENT '分析类型: structure/parameterization/correlation/optimization/security',

    -- 分析结果
    result_summary  TEXT COMMENT '分析摘要',
    result_detail   LONGTEXT COMMENT '详细分析结果',
    suggestions     JSON COMMENT '建议列表',
    risk_items      JSON COMMENT '风险项列表',

    -- AI 信息
    model_used      VARCHAR(100) DEFAULT 'deepseek-v4-pro' COMMENT '使用的AI模型',
    analysis_time   INT DEFAULT 0 COMMENT '分析耗时(毫秒)',

    created_by      BIGINT UNSIGNED COMMENT '创建用户ID',
    created_at      DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at      DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,

    UNIQUE KEY uk_analysis_id (analysis_id),
    INDEX idx_script_id (script_id),
    INDEX idx_analysis_type (analysis_type),
    INDEX idx_created_at (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='脚本分析记录表';

-- ============================================================
-- 9. 操作日志表 (operation_logs)
-- 审计日志，记录所有关键操作
-- ============================================================
CREATE TABLE IF NOT EXISTS operation_logs (
    id              BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    log_id          VARCHAR(64) NOT NULL COMMENT '日志唯一标识',

    -- 操作信息
    operation_type  VARCHAR(50) NOT NULL COMMENT '操作类型: create_script/execute_test/generate_report/etc',
    operation_desc  VARCHAR(255) COMMENT '操作描述',

    -- 操作对象
    target_type     VARCHAR(50) COMMENT '对象类型: script/task/report/data/config',
    target_id       VARCHAR(64) COMMENT '对象ID',

    -- 操作结果
    status          VARCHAR(20) DEFAULT 'success' COMMENT '状态: success/failed',
    error_message   TEXT COMMENT '错误信息',

    -- 请求信息
    request_ip      VARCHAR(50) COMMENT '请求IP',
    request_method  VARCHAR(10) COMMENT 'HTTP方法',
    request_path    VARCHAR(255) COMMENT '请求路径',
    request_params  JSON COMMENT '请求参数',
    response_data   JSON COMMENT '响应数据',

    -- 耗时
    execution_time  INT DEFAULT 0 COMMENT '执行耗时(毫秒)',

    -- 用户信息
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
-- 10. 系统监控表 (system_monitoring)
-- 存储系统运行状态监控数据
-- ============================================================
CREATE TABLE IF NOT EXISTS system_monitoring (
    id              BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,

    -- 系统资源
    cpu_usage       DECIMAL(5,2) COMMENT 'CPU使用率(%)',
    memory_usage    DECIMAL(5,2) COMMENT '内存使用率(%)',
    disk_usage      DECIMAL(5,2) COMMENT '磁盘使用率(%)',

    -- 服务状态
    backend_status  VARCHAR(20) DEFAULT 'running' COMMENT '后端状态',
    ai_api_status   VARCHAR(20) DEFAULT 'connected' COMMENT 'AI接口状态',
    jmeter_status   VARCHAR(20) DEFAULT 'ready' COMMENT 'JMeter状态',

    -- 统计信息
    active_tasks    INT DEFAULT 0 COMMENT '活跃任务数',
    queued_tasks    INT DEFAULT 0 COMMENT '排队任务数',
    total_scripts   INT DEFAULT 0 COMMENT '总脚本数',
    total_reports   INT DEFAULT 0 COMMENT '总报告数',

    recorded_at     DATETIME DEFAULT CURRENT_TIMESTAMP,

    INDEX idx_recorded_at (recorded_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='系统监控表';

-- ============================================================
-- 插入默认系统配置
-- ============================================================
INSERT INTO system_configs (config_key, config_value, config_type, category, description, is_encrypted) VALUES
('openai_api_key', '', 'string', 'openai', 'OpenAI API密钥', 1),
('openai_base_url', 'https://dashscope.aliyuncs.com/compatible-mode/v1', 'string', 'openai', 'OpenAI API基础地址', 0),
('openai_model', 'deepseek-v4-pro', 'string', 'openai', '默认使用的AI模型', 0),
('openai_temperature', '0.7', 'float', 'openai', '生成温度参数', 0),
('openai_timeout', '120', 'int', 'openai', 'API请求超时时间(秒)', 0),

('jmeter_path', '/usr/local/jmeter/bin/jmeter', 'string', 'jmeter', 'JMeter可执行文件路径', 0),
('nmap_path', '/usr/bin/nmap', 'string', 'nmap', 'Nmap可执行文件路径', 0),
('jmeter_path_windows', 'C:\\tool\\apache-jmeter-5.6\\apache-jmeter-5.6\\bin\\jmeter.bat', 'string', 'jmeter', 'Windows平台JMeter路径', 0),
('jmeter_path_linux', '/opt/jmeter/bin/jmeter', 'string', 'jmeter', 'Linux平台JMeter路径', 0),
('jmeter_path_macos', '/usr/local/bin/jmeter', 'string', 'jmeter', 'macOS平台JMeter路径', 0),
('jmeter_version', '5.6.3', 'string', 'jmeter', 'JMeter版本要求', 0),
('jmeter_heap_size', '512m', 'string', 'jmeter', 'JMeter堆内存大小', 0),

('system_name', 'JMeter AI智能测试平台', 'string', 'system', '系统名称', 0),
('system_version', '1.0.0', 'string', 'system', '系统版本', 0),
('system_language', 'zh-CN', 'string', 'system', '系统语言', 0),
('auto_save_report', '1', 'bool', 'system', '是否自动保存报告', 0),
('debug_mode', '0', 'bool', 'system', '是否开启调试模式', 0),
('max_concurrent_tasks', '3', 'int', 'system', '最大并发任务数', 0),
('task_timeout', '3600', 'int', 'system', '任务超时时间(秒)', 0),

('report_retention_days', '90', 'int', 'advanced', '报告保留天数', 0),
('log_retention_days', '30', 'int', 'advanced', '日志保留天数', 0),
('max_file_upload_size', '10485760', 'int', 'advanced', '最大文件上传大小(字节)', 0),
('enable_websocket', '1', 'bool', 'advanced', '是否启用WebSocket实时推送', 0),
('enable_notification', '1', 'bool', 'advanced', '是否启用任务完成通知', 0)
ON DUPLICATE KEY UPDATE updated_at = CURRENT_TIMESTAMP;

-- ============================================================
-- 11. 脚本生成历史表 (script_generation_history)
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
-- 12. Nmap 扫描记录表 (nmap_scans)
-- ============================================================
CREATE TABLE IF NOT EXISTS nmap_scans (
    id              BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    scan_id         VARCHAR(64) NOT NULL COMMENT '扫描唯一标识',
    name            VARCHAR(255) NOT NULL COMMENT '扫描名称',
    description     TEXT COMMENT '扫描描述',
    target          VARCHAR(500) NOT NULL COMMENT '目标主机/网络',
    script_content  TEXT COMMENT 'NSE 脚本内容',
    script_path     VARCHAR(500) COMMENT 'NSE 脚本保存路径',
    output_format   VARCHAR(20) DEFAULT 'xml' COMMENT '输出格式',
    nmap_args       VARCHAR(500) COMMENT 'nmap 完整参数',
    status          VARCHAR(20) DEFAULT 'pending' COMMENT '状态',
    result_path     VARCHAR(500) COMMENT '扫描结果文件路径',
    result_content  TEXT COMMENT '扫描结果内容',
    model_used      VARCHAR(100) COMMENT 'AI 模型',
    generation_time INT DEFAULT 0 COMMENT '生成耗时 ms',
    execution_time  INT DEFAULT 0 COMMENT '执行耗时 秒',
    last_heartbeat  DATETIME DEFAULT NULL COMMENT '最后心跳时间（用于判断挂起）',
    created_by      BIGINT UNSIGNED COMMENT '创建用户 ID',
    created_at      DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at      DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY uk_scan_id (scan_id),
    INDEX idx_name (name),
    INDEX idx_status (status),
    INDEX idx_created_at (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='Nmap扫描记录表';

-- ============================================================
-- 13. Prompt 模板表 (prompt_templates)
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
-- 14. 角色表 (roles)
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
-- 15. 权限表 (permissions)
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
-- 16. 角色权限关联表 (role_permissions)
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
-- 17. 用户操作日志表 (user_logs)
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
-- 初始化角色数据
-- ============================================================
INSERT INTO roles (role_code, role_name, description) VALUES
('system_admin', '系统管理员', '拥有系统全部权限'),
('test_architect', '测试架构师', '可管理脚本、测试数据、执行测试，无系统设置权限'),
('test_engineer', '测试工程师', '基础权限，可执行测试和查看报告')
ON DUPLICATE KEY UPDATE updated_at = CURRENT_TIMESTAMP;

-- ============================================================
-- 初始化权限数据
-- ============================================================
INSERT INTO permissions (permission_code, permission_name, menu_path) VALUES
('dashboard',        '项目首页',            '/dashboard'),
('script_view',      'AI-测试创建和执行',   '/script'),
('script_manage',    '管理脚本',            '/script'),
('test_execute',     '执行测试',            '/test'),
('data_view',        '测试数据管理',        '/data'),
('data_manage',      '管理测试数据',        '/data'),
('report_view',      '测试报告管理',        '/report'),
('report_download',  '下载报告',            '/report'),
('nmap_scan',        'Nmap扫描',            '/nmap'),
('prompt_manage',    'Prompt模板管理',      '/prompt'),
('settings',         '系统配置管理',        '/settings'),
('user_manage',      '用户管理',            '/admin/users')
ON DUPLICATE KEY UPDATE permission_name = VALUES(permission_name);

-- ============================================================
-- 初始化角色权限关联
-- ============================================================
-- system_admin = 全部权限
INSERT INTO role_permissions (role_id, permission_id)
SELECT 1, id FROM permissions
WHERE NOT EXISTS (SELECT 1 FROM role_permissions WHERE role_id = 1 AND permission_id = permissions.id);

-- test_architect：除 prompt_manage + settings + user_manage
INSERT INTO role_permissions (role_id, permission_id)
SELECT 2, id FROM permissions WHERE permission_code NOT IN ('prompt_manage', 'settings', 'user_manage')
AND NOT EXISTS (SELECT 1 FROM role_permissions WHERE role_id = 2 AND permission_id = permissions.id);

-- test_engineer：仅查看权限 + 执行
INSERT INTO role_permissions (role_id, permission_id)
SELECT 3, id FROM permissions WHERE permission_code IN (
  'dashboard', 'script_view', 'test_execute', 'data_view', 'report_view', 'report_download', 'nmap_scan'
)
AND NOT EXISTS (SELECT 1 FROM role_permissions WHERE role_id = 3 AND permission_id = permissions.id);

-- ============================================================
-- 18. 对话表 (conversations)
-- ============================================================
CREATE TABLE IF NOT EXISTS conversations (
    id              BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    conversation_id VARCHAR(64) NOT NULL COMMENT '对话唯一标识(UUID)',
    title           VARCHAR(255) COMMENT '对话标题',
    service_type    VARCHAR(30) DEFAULT 'jmeter' COMMENT '服务类型: jmeter/playwright/nmap',
    created_by      BIGINT UNSIGNED COMMENT '创建用户ID',
    created_at      DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at      DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY uk_conversation_id (conversation_id),
    INDEX idx_service_type (service_type),
    INDEX idx_created_by (created_by),
    INDEX idx_created_at (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='对话表';

-- ============================================================
-- 19. 对话消息表 (conversation_messages)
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
-- 20. Nmap 执行任务表 (nmap_tasks) — 对标 TestTask
-- ============================================================
CREATE TABLE IF NOT EXISTS nmap_tasks (
    id              BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    task_id         VARCHAR(64) NOT NULL COMMENT '任务唯一标识',
    task_name       VARCHAR(255) NOT NULL COMMENT '任务名称',
    scan_id         VARCHAR(64) NOT NULL COMMENT '关联脚本 scan_id',
    scan_name       VARCHAR(255) COMMENT '脚本名称',
    target          VARCHAR(500) COMMENT '扫描目标',
    status          VARCHAR(20) DEFAULT 'pending' COMMENT '状态: pending/running/completed/failed/stopped',
    CONSTRAINT chk_nmap_task_status CHECK (status IN ('pending','running','completed','failed','stopped')),
    progress        INT DEFAULT 0 COMMENT '进度%',
    message         VARCHAR(500) COMMENT '状态消息',
    nmap_args       VARCHAR(500) COMMENT 'nmap 完整参数',
    result_path     VARCHAR(500) COMMENT '扫描结果文件路径',
    result_content  TEXT COMMENT '扫描结果内容',
    execution_time  INT DEFAULT 0 COMMENT '执行耗时 秒',
    last_heartbeat  DATETIME COMMENT '最后心跳时间',
    created_by      BIGINT UNSIGNED COMMENT '创建用户 ID',
    created_at      DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at      DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY uk_task_id (task_id),
    INDEX idx_scan_id (scan_id),
    INDEX idx_task_name (task_name),
    INDEX idx_status (status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='Nmap执行任务表';

-- ============================================================
-- 20. Nmap 扫描报告表 (nmap_scan_reports)
-- ============================================================
CREATE TABLE IF NOT EXISTS nmap_scan_reports (
    id              BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    report_id       VARCHAR(64) NOT NULL COMMENT '报告唯一标识',
    scan_id         VARCHAR(64) COMMENT '关联扫描ID',
    scan_name       VARCHAR(255) COMMENT '扫描名称',
    target          VARCHAR(500) COMMENT '扫描目标',
    report_type     VARCHAR(20) DEFAULT 'nmap_scan' COMMENT '报告类型: nmap_scan/nmap_api',
    file_name       VARCHAR(255) COMMENT '文件名',
    file_path       VARCHAR(500) COMMENT '文件存储路径',
    file_size       BIGINT UNSIGNED DEFAULT 0 COMMENT '文件大小',
    ai_analysis     TEXT COMMENT 'AI 分析报告内容',
    risk_level      VARCHAR(20) DEFAULT 'low' COMMENT '风险等级',
    status          VARCHAR(20) DEFAULT 'completed' COMMENT '状态',
    download_count  INT DEFAULT 0 COMMENT '下载次数',
    created_by      BIGINT UNSIGNED COMMENT '创建用户 ID',
    created_at      DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at      DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY uk_report_id (report_id),
    INDEX idx_report_type (report_type),
    INDEX idx_created_at (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='Nmap 扫描报告表';

-- ============================================================
-- 21. Nmap-API 报告表 (nmap_api_reports)
-- ============================================================
CREATE TABLE IF NOT EXISTS nmap_api_reports (
    id              BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    report_id       VARCHAR(64) NOT NULL COMMENT '报告唯一标识',
    target          VARCHAR(500) COMMENT '扫描目标 URL',
    requirement     TEXT COMMENT '需求描述',
    file_name       VARCHAR(255) COMMENT '文件名',
    file_path       VARCHAR(500) COMMENT '文件存储路径',
    file_size       BIGINT UNSIGNED DEFAULT 0 COMMENT '文件大小',
    content         TEXT COMMENT 'AI 生成的 API 测试建议内容',
    model_used      VARCHAR(100) COMMENT '使用的 AI 模型',
    status          VARCHAR(20) DEFAULT 'completed' COMMENT '状态',
    download_count  INT DEFAULT 0 COMMENT '下载次数',
    created_by      BIGINT UNSIGNED COMMENT '创建用户 ID',
    created_at      DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at      DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY uk_report_id (report_id),
    INDEX idx_created_at (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='Nmap-API 报告表';

-- ============================================================
-- 22. AI 响应日志表 (ai_response_logs)
-- 记录 AI 生成请求的原始 prompt 和响应，用于调试和审计
-- ============================================================
CREATE TABLE IF NOT EXISTS ai_response_logs (
    id              BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    platform        VARCHAR(32) NOT NULL COMMENT '平台: jmeter|nmap|playwright|pytest',
    req_type        VARCHAR(32) NOT NULL COMMENT '请求类型: generate|execute|batch_generate',
    req_id          VARCHAR(64) NOT NULL COMMENT '关联ID: script_id/batch_id/task_id',
    req_prompt      TEXT COMMENT '发送给 AI 的原始 prompt',
    resp_content    LONGBLOB COMMENT 'AI 返回的原始内容',
    model           VARCHAR(64) COMMENT '使用的 AI 模型',
    duration_ms     INT COMMENT '请求耗时(毫秒)',
    created_by      VARCHAR(50) COMMENT '创建用户名称',
    template_name   VARCHAR(100) COMMENT '使用的模板名称',
    script_name     VARCHAR(255) COMMENT '生成的脚本名称',
    status          VARCHAR(20) COMMENT '状态: running/success/failed',
    error_message   TEXT COMMENT '失败原因',
    created_at      DATETIME DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_platform (platform),
    INDEX idx_req_type (req_type),
    INDEX idx_req_id (req_id),
    INDEX idx_created_at (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='AI响应日志表';

-- ============================================================
-- 23. 批量执行任务表 (batch_jobs)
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
-- 创建数据库用户（生产环境建议）
-- ============================================================
-- CREATE USER 'jmeter_ai'@'localhost' IDENTIFIED BY 'your_secure_password';
-- GRANT ALL PRIVILEGES ON jmeter_ai_platform.* TO 'jmeter_ai'@'localhost';
-- FLUSH PRIVILEGES;
