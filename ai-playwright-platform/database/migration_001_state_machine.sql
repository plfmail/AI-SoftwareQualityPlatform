-- ============================================================
-- 迁移脚本: 状态机 A 化 — 数据库层补齐
-- 版本: migration_001_state_machine
-- 日期: 2026-06-19
-- 目标: 为 PlaywrightTask / PytestTask / BatchJob 添加 CHECK 约束
--       同步 BatchJob.status default "running" → "pending"
-- 注意: 执行前请确认存量数据 status 值均在合法范围内
-- ============================================================

USE playwright_ai_platform;

-- ============================================================
-- 1. batch_jobs: default 值同步
-- ============================================================
ALTER TABLE batch_jobs
    MODIFY COLUMN status VARCHAR(20) DEFAULT 'pending' COMMENT '状态: pending/running/completed/stopped/failed';

-- ============================================================
-- 2. batch_jobs: CHECK 约束
-- ============================================================
ALTER TABLE batch_jobs
    ADD CONSTRAINT chk_batch_job_status
    CHECK (status IN ('pending','running','completed','stopped','failed'));

-- ============================================================
-- 3. playwright_tasks: CHECK 约束
-- ============================================================
ALTER TABLE playwright_tasks
    ADD CONSTRAINT chk_playwright_task_status
    CHECK (status IN ('pending','running','completed','failed','error','timeout','stopped'));

-- ============================================================
-- 4. pytest_tasks: CHECK 约束
-- ============================================================
ALTER TABLE pytest_tasks
    ADD CONSTRAINT chk_pytest_task_status
    CHECK (status IN ('pending','running','completed','failed','error','timeout','stopped'));
