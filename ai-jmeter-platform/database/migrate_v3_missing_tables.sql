-- ============================================================
-- V3 补充表：补齐 models.py 中定义但 schema.sql/schema_v2.sql 未创建的表
-- 注意：由于历史数据兼容性，暂不添加严格外键约束
-- ============================================================
USE jmeter_ai_platform;

-- 1. 项目表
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

-- 2. 项目成员表
CREATE TABLE IF NOT EXISTS project_members (
    id              BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    project_id      BIGINT UNSIGNED NOT NULL COMMENT '项目 ID',
    user_id         BIGINT UNSIGNED NOT NULL COMMENT '用户 ID',
    role            VARCHAR(20) DEFAULT 'member' COMMENT 'owner/admin/member',
    joined_at       DATETIME DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uq_project_member (project_id, user_id),
    INDEX idx_user_id (user_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='项目成员表';

-- 3. API 环境表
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

-- 4. API 环境变量表
CREATE TABLE IF NOT EXISTS api_environment_variables (
    id              BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    environment_id  BIGINT UNSIGNED NOT NULL COMMENT '所属环境',
    `key`           VARCHAR(200) NOT NULL COMMENT '变量名',
    `value`         TEXT COMMENT '变量值',
    description     TEXT COMMENT '变量说明',
    created_at      DATETIME DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_environment_id (environment_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='API 环境变量表';

-- 5. 自定义函数表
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

-- 6. 脚本标签表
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

-- 7. 脚本标签关联表
CREATE TABLE IF NOT EXISTS script_tag_links (
    script_id       BIGINT UNSIGNED NOT NULL COMMENT '脚本 ID',
    tag_id          BIGINT UNSIGNED NOT NULL COMMENT '标签 ID',
    PRIMARY KEY (script_id, tag_id),
    INDEX idx_tag_id (tag_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='脚本标签关联表';

