-- ============================================================
-- Mobile Test Platform - MySQL 数据库设计
-- 版本: 1.0.0
-- 字符集: utf8mb4
-- ============================================================

CREATE DATABASE IF NOT EXISTS mobile_test_platform
    DEFAULT CHARACTER SET utf8mb4
    DEFAULT COLLATE utf8mb4_unicode_ci;

USE mobile_test_platform;

-- ============================================================
-- 1. 用户表 (users)
-- ============================================================
CREATE TABLE IF NOT EXISTS users (
    id              BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    username        VARCHAR(50) NOT NULL COMMENT '用户名',
    password_hash   VARCHAR(255) NOT NULL COMMENT '密码哈希',
    email           VARCHAR(100) COMMENT '邮箱',
    phone           VARCHAR(20) COMMENT '手机号',
    department      VARCHAR(50) COMMENT '部门/团队',
    role            VARCHAR(30) DEFAULT 'test_engineer' COMMENT '角色: admin/test_engineer',
    status          TINYINT(1) DEFAULT 1 COMMENT '状态: 1启用 0禁用',
    created_at      DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at      DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY uk_username (username),
    INDEX idx_status (status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='用户表';

-- ============================================================
-- 2. 测试场景表 (test_scenarios)
-- ============================================================
CREATE TABLE IF NOT EXISTS test_scenarios (
    id              BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    name            VARCHAR(255) NOT NULL COMMENT '场景名称',
    goal            TEXT COMMENT '测试目标',
    steps           JSON COMMENT '测试步骤 JSON 数组',
    platform        VARCHAR(20) DEFAULT 'android' COMMENT '平台: android/ios/react-native',
    status          VARCHAR(20) DEFAULT 'active' COMMENT '状态: active/archived/deleted',
    user_id         BIGINT UNSIGNED COMMENT '创建用户ID',
    created_at      DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at      DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_user_id (user_id),
    INDEX idx_status (status),
    INDEX idx_created_at (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='测试场景表';

-- ============================================================
-- 3. 测试报告表 (test_reports)
-- ============================================================
CREATE TABLE IF NOT EXISTS test_reports (
    id              BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    scenario_id     BIGINT UNSIGNED COMMENT '关联场景ID',
    scenario_name   VARCHAR(255) COMMENT '场景名称',
    package_name    VARCHAR(100) COMMENT '应用包名',
    status          VARCHAR(20) DEFAULT 'running' COMMENT '状态: running/completed/failed',
    logs_enabled    TINYINT(1) DEFAULT 1 COMMENT '是否记录日志',
    screenshots_enabled TINYINT(1) DEFAULT 1 COMMENT '是否截图',
    recording_enabled TINYINT(1) DEFAULT 0 COMMENT '是否录屏',
    started_at      DATETIME COMMENT '开始时间',
    ended_at        DATETIME COMMENT '结束时间',
    duration_ms     BIGINT DEFAULT 0 COMMENT '耗时(毫秒)',
    events          JSON COMMENT '事件列表 JSON',
    video_chunks    JSON COMMENT '视频片段路径 JSON 数组',
    result_path     VARCHAR(500) COMMENT '报告结果路径',
    user_id         BIGINT UNSIGNED COMMENT '执行用户ID',
    created_at      DATETIME DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_scenario_id (scenario_id),
    INDEX idx_status (status),
    INDEX idx_started_at (started_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='测试报告表';
