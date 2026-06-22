-- ============================================================
-- Portal 统一认证 - 数据库初始化
-- ============================================================
CREATE DATABASE IF NOT EXISTS auth
    DEFAULT CHARACTER SET utf8mb4
    DEFAULT COLLATE utf8mb4_unicode_ci;

CREATE DATABASE IF NOT EXISTS playwright_ai_platform
    DEFAULT CHARACTER SET utf8mb4
    DEFAULT COLLATE utf8mb4_unicode_ci;

CREATE DATABASE IF NOT EXISTS mobile_test_platform
    DEFAULT CHARACTER SET utf8mb4
    DEFAULT COLLATE utf8mb4_unicode_ci;

USE auth;

CREATE TABLE IF NOT EXISTS users (
    id              BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    username        VARCHAR(50) NOT NULL UNIQUE,
    password_hash   VARCHAR(255) NOT NULL,
    email           VARCHAR(100),
    phone           VARCHAR(20),
    department      VARCHAR(50),
    description     VARCHAR(255),
    role            VARCHAR(30) DEFAULT 'test_engineer',
    status          TINYINT(1) DEFAULT 1,
    last_login_at   DATETIME,
    last_login_ip   VARCHAR(50),
    created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 预置管理员 (admin / Admin@123456)
INSERT INTO users (username, password_hash, email, role, status)
VALUES ('admin', '$2b$12$/bZ.Dfu.ltb7QN2tNwZ62Ot5YrDZYto0qwRYRkKk5hgLnHiDvwMFu', 'admin@ai-platform.com', 'system_admin', 1)
ON DUPLICATE KEY UPDATE username=username;