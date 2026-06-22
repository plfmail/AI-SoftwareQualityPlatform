-- ============================================================
-- V3 三层架构迁移 — ALTER TABLE 语句
-- 数据库: playwright_ai_platform
-- 用法: mysql -u root -p playwright_ai_platform < migrate_to_v3.sql
-- 
-- db.create_all() 已处理新建表。本脚本处理对已有表的 ALTER。
-- ============================================================

-- 1. playwright_scripts: 新增 project_id + environment_id
ALTER TABLE playwright_scripts
    ADD COLUMN IF NOT EXISTS project_id BIGINT DEFAULT NULL COMMENT '所属项目 (NULL=向后兼容)',
    ADD COLUMN IF NOT EXISTS environment_id BIGINT DEFAULT NULL COMMENT '默认执行环境',
    ADD INDEX IF NOT EXISTS idx_pw_scripts_project (project_id),
    ADD INDEX IF NOT EXISTS idx_pw_scripts_env (environment_id);

-- 2. pytest_scripts: 新增 project_id + environment_id
ALTER TABLE pytest_scripts
    ADD COLUMN IF NOT EXISTS project_id BIGINT DEFAULT NULL COMMENT '所属项目 (NULL=向后兼容)',
    ADD COLUMN IF NOT EXISTS environment_id BIGINT DEFAULT NULL COMMENT '默认执行环境',
    ADD INDEX IF NOT EXISTS idx_pt_scripts_project (project_id),
    ADD INDEX IF NOT EXISTS idx_pt_scripts_env (environment_id);

-- 3. playwright_tasks: 新增 suite_id + environment_id
ALTER TABLE playwright_tasks
    ADD COLUMN IF NOT EXISTS suite_id BIGINT DEFAULT NULL COMMENT '关联测试套件',
    ADD COLUMN IF NOT EXISTS environment_id BIGINT DEFAULT NULL COMMENT '执行环境',
    ADD INDEX IF NOT EXISTS idx_pw_tasks_suite (suite_id),
    ADD INDEX IF NOT EXISTS idx_pw_tasks_env (environment_id);

-- 4. pytest_tasks: 新增 suite_id + environment_id
ALTER TABLE pytest_tasks
    ADD COLUMN IF NOT EXISTS suite_id BIGINT DEFAULT NULL COMMENT '关联测试套件',
    ADD COLUMN IF NOT EXISTS environment_id BIGINT DEFAULT NULL COMMENT '执行环境',
    ADD INDEX IF NOT EXISTS idx_pt_tasks_suite (suite_id),
    ADD INDEX IF NOT EXISTS idx_pt_tasks_env (environment_id);

-- 5. 验证 — 列出新增表 (共16张)
SELECT TABLE_NAME FROM information_schema.TABLES
WHERE TABLE_SCHEMA = 'playwright_ai_platform'
  AND TABLE_NAME IN (
    'projects','project_members','api_environments','api_environment_variables',
    'api_custom_functions','script_tags','script_tag_links',
    'playwright_script_versions','pytest_script_versions',
    'api_test_reports','api_test_report_details',
    'test_suites','suite_scripts','task_case_results',
    'scheduled_tasks','task_execution_records'
);
