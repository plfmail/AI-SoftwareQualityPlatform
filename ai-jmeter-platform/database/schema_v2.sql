-- ============================================================
-- JMeter AI 智能测试平台 - MySQL 数据库设计 V2/V3 (与 models.py 对齐)
-- 版本: 3.0.0
-- 字符集: utf8mb4
-- 说明: 本文件在 schema.sql 之后执行，补齐 V2/V3 表结构
--       主键/外键统一使用 BIGINT UNSIGNED，与 schema.sql 保持一致
-- ============================================================

USE jmeter_ai_platform;

-- ============================================================
-- 1. 项目与成员
-- ============================================================
CREATE TABLE IF NOT EXISTS projects (
    id              BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    name            VARCHAR(100) NOT NULL COMMENT '项目名称',
    description     TEXT COMMENT '项目描述',
    creator_id      BIGINT UNSIGNED COMMENT '创建人 ID',
    created_at      DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at      DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY uk_name (name),
    INDEX idx_creator_id (creator_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='项目表';

CREATE TABLE IF NOT EXISTS project_members (
    id              BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    project_id      BIGINT UNSIGNED NOT NULL COMMENT '项目 ID',
    user_id         BIGINT UNSIGNED NOT NULL COMMENT '用户 ID',
    role            VARCHAR(20) DEFAULT 'member' COMMENT 'owner/admin/member',
    joined_at       DATETIME DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uq_project_member (project_id, user_id),
    INDEX idx_user_id (user_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='项目成员表';

-- ============================================================
-- 2. 环境管理
-- ============================================================
CREATE TABLE IF NOT EXISTS api_environments (
    id              BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    name            VARCHAR(100) NOT NULL COMMENT '环境名称',
    project_id      BIGINT UNSIGNED NOT NULL COMMENT '所属项目',
    base_url        VARCHAR(500) DEFAULT '' COMMENT '基础 URL',
    description     TEXT COMMENT '环境描述',
    is_default      TINYINT(1) DEFAULT 0 COMMENT '是否默认环境',
    created_by      BIGINT UNSIGNED COMMENT '创建人',
    created_at      DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at      DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_project_id (project_id),
    INDEX idx_created_by (created_by)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='API 环境表';

CREATE TABLE IF NOT EXISTS api_environment_variables (
    id              BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    environment_id  BIGINT UNSIGNED NOT NULL COMMENT '所属环境',
    `key`           VARCHAR(200) NOT NULL COMMENT '变量名',
    `value`         TEXT COMMENT '变量值',
    description     TEXT COMMENT '变量说明',
    created_at      DATETIME DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_environment_id (environment_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='API 环境变量表';

-- ============================================================
-- 3. 自定义函数
-- ============================================================
CREATE TABLE IF NOT EXISTS api_custom_functions (
    id              BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    name            VARCHAR(100) NOT NULL COMMENT '函数名称',
    code            TEXT NOT NULL COMMENT 'Python 函数体',
    description     TEXT COMMENT '函数描述',
    project_id      BIGINT UNSIGNED NOT NULL COMMENT '所属项目',
    is_active       TINYINT(1) DEFAULT 1 COMMENT '是否启用',
    created_by      BIGINT UNSIGNED COMMENT '创建人',
    created_at      DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at      DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY uq_func_name_project (name, project_id),
    INDEX idx_project_id (project_id),
    INDEX idx_created_by (created_by)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='自定义函数表';

-- ============================================================
-- 4. 脚本标签
-- ============================================================
CREATE TABLE IF NOT EXISTS script_tags (
    id              BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    name            VARCHAR(50) NOT NULL COMMENT '标签名称',
    color           VARCHAR(20) DEFAULT '#1890ff' COMMENT '标签颜色',
    project_id      BIGINT UNSIGNED NOT NULL COMMENT '所属项目',
    created_by      BIGINT UNSIGNED COMMENT '创建人',
    created_at      DATETIME DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uq_tag_name_project (name, project_id),
    INDEX idx_project_id (project_id),
    INDEX idx_created_by (created_by)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='脚本标签表';

CREATE TABLE IF NOT EXISTS script_tag_links (
    script_id       BIGINT UNSIGNED NOT NULL COMMENT '脚本 ID',
    tag_id          BIGINT UNSIGNED NOT NULL COMMENT '标签 ID',
    PRIMARY KEY (script_id, tag_id),
    INDEX idx_tag_id (tag_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='脚本标签关联表';

-- ============================================================
-- 5. 脚本模板与版本
-- ============================================================
CREATE TABLE IF NOT EXISTS script_templates (
    id              BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    template_id     VARCHAR(64) NOT NULL COMMENT '模板唯一标识(UUID)',
    name            VARCHAR(255) NOT NULL COMMENT '模板名称',
    description     TEXT COMMENT '模板描述/需求原文',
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
    UNIQUE KEY uk_template_id (template_id),
    INDEX idx_name (name),
    INDEX idx_status (status),
    INDEX idx_created_at (created_at),
    FULLTEXT INDEX ft_content (content) WITH PARSER ngram
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='脚本模板表';

CREATE TABLE IF NOT EXISTS jmeter_script_versions (
    id              BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    version_id      VARCHAR(64) NOT NULL COMMENT '版本唯一标识',
    script_id       BIGINT UNSIGNED NOT NULL COMMENT '关联脚本 ID',
    version_number  INT DEFAULT 1,
    content         LONGTEXT COMMENT '该版本的 JMX XML 内容',
    file_path       VARCHAR(500),
    file_size       BIGINT UNSIGNED DEFAULT 0,
    change_log      TEXT,
    model_used      VARCHAR(100) DEFAULT 'deepseek-v4-pro',
    generation_time INT DEFAULT 0,
    created_by      BIGINT UNSIGNED,
    created_at      DATETIME DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uq_version_id (version_id),
    UNIQUE KEY uq_script_version (script_id, version_number),
    INDEX idx_script_id (script_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='脚本版本表';

-- ============================================================
-- 6. 测试报告
-- ============================================================
CREATE TABLE IF NOT EXISTS api_test_reports (
    id              BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    report_id       VARCHAR(64) NOT NULL COMMENT '报告唯一标识',
    name            VARCHAR(200) NOT NULL COMMENT '报告名称',
    script_id       BIGINT UNSIGNED NOT NULL COMMENT '关联脚本 ID',
    task_id         VARCHAR(64) COMMENT '关联任务 ID',
    status          VARCHAR(20) DEFAULT 'pending' COMMENT '状态',
    success_count   INT DEFAULT 0,
    fail_count      INT DEFAULT 0,
    error_count     INT DEFAULT 0,
    duration        FLOAT DEFAULT 0,
    start_time      DATETIME,
    end_time        DATETIME,
    summary         JSON,
    environment_id  BIGINT UNSIGNED COMMENT '环境 ID',
    executed_by     BIGINT UNSIGNED COMMENT '执行人',
    created_at      DATETIME DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uk_report_id (report_id),
    INDEX idx_task_id (task_id),
    INDEX idx_status (status),
    INDEX idx_script_id (script_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='测试报告表';

CREATE TABLE IF NOT EXISTS api_test_report_details (
    id              BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    report_id       BIGINT UNSIGNED NOT NULL COMMENT '关联报告 ID',
    step_name       VARCHAR(200) COMMENT '步骤名称',
    success         TINYINT(1) DEFAULT 1,
    elapsed         FLOAT DEFAULT 0,
    request         JSON,
    response        JSON,
    validators      JSON,
    extracted_variables JSON,
    attachment      TEXT,
    INDEX idx_report_id (report_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='测试报告明细表';

-- ============================================================
-- 7. 测试套件
-- ============================================================
CREATE TABLE IF NOT EXISTS test_suites (
    id              BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    suite_id        VARCHAR(64) NOT NULL COMMENT '套件唯一标识(UUID)',
    name            VARCHAR(255) NOT NULL COMMENT '套件名称',
    description     TEXT COMMENT '套件描述',
    project_id      BIGINT UNSIGNED NOT NULL COMMENT '所属项目',
    fail_fast       TINYINT(1) DEFAULT 0 COMMENT '是否快速失败',
    priority        VARCHAR(2) DEFAULT 'P2' COMMENT '优先级',
    created_by      BIGINT UNSIGNED COMMENT '创建用户ID',
    created_at      DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at      DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY uk_suite_id (suite_id),
    UNIQUE KEY uq_suite_name_project (name, project_id),
    INDEX idx_name (name),
    INDEX idx_project_id (project_id),
    INDEX idx_created_at (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='测试套件表';

CREATE TABLE IF NOT EXISTS suite_scripts (
    id              BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    suite_id        BIGINT UNSIGNED NOT NULL COMMENT '关联套件 ID',
    script_id       BIGINT UNSIGNED NOT NULL COMMENT '关联脚本 ID',
    version_id      BIGINT UNSIGNED COMMENT '关联脚本版本 ID',
    `order`         INT DEFAULT 0 COMMENT '执行顺序',
    thread_count    INT DEFAULT 1 COMMENT '线程数',
    duration        INT DEFAULT 0 COMMENT '持续时间(秒)',
    ramp_up         INT DEFAULT 0 COMMENT '启动时间(秒)',
    created_at      DATETIME DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uq_suite_script (suite_id, script_id),
    INDEX idx_suite_id (suite_id),
    INDEX idx_script_id (script_id),
    INDEX idx_version_id (version_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='套件脚本关联表';

-- ============================================================
-- 8. 测试执行
-- ============================================================
CREATE TABLE IF NOT EXISTS test_executions (
    id              BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    execution_id    VARCHAR(64) NOT NULL COMMENT '执行唯一标识(UUID)',
    suite_id        VARCHAR(64) COMMENT '关联套件ID（可为空，表示单脚本执行）',
    version_id      VARCHAR(64) COMMENT '关联脚本版本ID（单脚本执行时必填）',
    execution_name  VARCHAR(255) NOT NULL COMMENT '执行名称',
    status          VARCHAR(20) DEFAULT 'pending' COMMENT '状态: pending/validating/running/analyzing/reporting/completed/failed/stopped/stalled',
    progress        INT DEFAULT 0 COMMENT '进度百分比(0-100)',
    message         VARCHAR(500) COMMENT '当前状态消息',
    thread_count    INT DEFAULT 1 COMMENT '线程数',
    duration        INT DEFAULT 0 COMMENT '持续时间(秒)',
    ramp_up         INT DEFAULT 0 COMMENT '启动时间(秒)',
    start_time      DATETIME COMMENT '开始执行时间',
    end_time        DATETIME COMMENT '结束时间',
    total_duration  INT DEFAULT 0 COMMENT '总耗时(秒)',
    log_file_path   VARCHAR(500) COMMENT 'JMeter日志文件路径',
    csv_file_path   VARCHAR(500) COMMENT 'CSV结果文件路径',
    xml_file_path   VARCHAR(500) COMMENT 'XML指标文件路径',
    report_file_path VARCHAR(500) COMMENT 'HTML报告文件路径',
    jmeter_log_path VARCHAR(500) COMMENT 'JMeter运行日志路径',
    last_heartbeat  DATETIME DEFAULT NULL COMMENT '最后心跳时间',
    error_type      VARCHAR(50) COMMENT '错误类型',
    error_message   TEXT COMMENT '错误详情',
    created_by      BIGINT UNSIGNED COMMENT '创建用户ID',
    created_at      DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at      DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY uk_execution_id (execution_id),
    INDEX idx_suite_id (suite_id),
    INDEX idx_version_id (version_id),
    INDEX idx_status (status),
    INDEX idx_created_at (created_at),
    INDEX idx_execution_name (execution_name)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='测试执行表';

CREATE TABLE IF NOT EXISTS execution_results (
    id              BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    execution_id    VARCHAR(64) NOT NULL COMMENT '关联执行ID',
    version_id      VARCHAR(64) NOT NULL COMMENT '关联脚本版本ID',
    status          VARCHAR(20) DEFAULT 'pending' COMMENT '状态: pending/running/completed/failed/stopped',
    metrics         JSON COMMENT '性能指标JSON',
    ai_analysis     TEXT COMMENT 'AI分析结果',
    risk_level      VARCHAR(20) DEFAULT 'low' COMMENT '风险等级: low/medium/high/critical',
    log_file_path   VARCHAR(500) COMMENT '日志文件路径',
    report_file_path VARCHAR(500) COMMENT '报告文件路径',
    start_time      DATETIME COMMENT '开始时间',
    end_time        DATETIME COMMENT '结束时间',
    duration        INT DEFAULT 0 COMMENT '执行耗时(秒)',
    created_at      DATETIME DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_execution_id (execution_id),
    INDEX idx_version_id (version_id),
    INDEX idx_status (status),
    INDEX idx_created_at (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='执行结果表';

-- ============================================================
-- 9. 更新现有 test_tasks 表的状态注释（添加 stalled 状态）
-- ============================================================
ALTER TABLE test_tasks
MODIFY COLUMN status VARCHAR(20) DEFAULT 'pending' COMMENT '状态: pending/validating/running/analyzing/reporting/completed/failed/stopped/stalled';

-- ============================================================
-- 10. 给已有表补 V3 列（与 models.py 中 init_db 迁移保持一致）
-- ============================================================
ALTER TABLE jmeter_scripts ADD COLUMN IF NOT EXISTS project_id BIGINT DEFAULT NULL COMMENT '所属项目';
ALTER TABLE jmeter_scripts ADD COLUMN IF NOT EXISTS environment_id BIGINT DEFAULT NULL COMMENT '环境 ID';
ALTER TABLE test_tasks ADD COLUMN IF NOT EXISTS suite_id BIGINT DEFAULT NULL COMMENT '套件 ID';
ALTER TABLE test_tasks ADD COLUMN IF NOT EXISTS environment_id BIGINT DEFAULT NULL COMMENT '环境 ID';

-- ============================================================
-- 11. 创建外键约束（如果需要）
-- ============================================================
-- 注意：由于历史数据兼容性，暂不添加严格的外键约束
-- 可以在数据迁移完成后添加
