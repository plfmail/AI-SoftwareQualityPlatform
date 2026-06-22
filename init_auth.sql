CREATE DATABASE IF NOT EXISTS auth CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE DATABASE IF NOT EXISTS playwright_ai_platform CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

USE auth;
CREATE TABLE IF NOT EXISTS users (
    id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    username VARCHAR(50) NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    email VARCHAR(100),
    phone VARCHAR(20),
    department VARCHAR(50),
    description VARCHAR(255),
    role VARCHAR(30) DEFAULT 'test_engineer',
    status TINYINT(1) DEFAULT 1,
    last_login_at DATETIME,
    last_login_ip VARCHAR(50),
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY uk_username (username)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

USE playwright_ai_platform;
CREATE TABLE IF NOT EXISTS users (
    id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    username VARCHAR(50) NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    email VARCHAR(100),
    phone VARCHAR(20),
    department VARCHAR(50),
    description VARCHAR(255),
    role VARCHAR(30) DEFAULT 'test_engineer',
    status TINYINT(1) DEFAULT 1,
    last_login_at DATETIME,
    last_login_ip VARCHAR(50),
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY uk_username (username)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

USE auth;
DROP TRIGGER IF EXISTS trg_auth_users_insert;
DROP TRIGGER IF EXISTS trg_auth_users_update;
DROP TRIGGER IF EXISTS trg_auth_users_delete;
DELIMITER $$
CREATE TRIGGER trg_auth_users_insert AFTER INSERT ON auth.users
FOR EACH ROW
BEGIN
    INSERT IGNORE INTO jmeter_ai_platform.users (id, username, password_hash, email, phone, department, description, role, status, last_login_at, last_login_ip, created_at, updated_at) VALUES (NEW.id, NEW.username, NEW.password_hash, NEW.email, NEW.phone, NEW.department, NEW.description, NEW.role, NEW.status, NEW.last_login_at, NEW.last_login_ip, NEW.created_at, NEW.updated_at);
    INSERT IGNORE INTO playwright_ai_platform.users (id, username, password_hash, email, phone, department, description, role, status, last_login_at, last_login_ip, created_at, updated_at) VALUES (NEW.id, NEW.username, NEW.password_hash, NEW.email, NEW.phone, NEW.department, NEW.description, NEW.role, NEW.status, NEW.last_login_at, NEW.last_login_ip, NEW.created_at, NEW.updated_at);
END$$

CREATE TRIGGER trg_auth_users_update AFTER UPDATE ON auth.users
FOR EACH ROW
BEGIN
    UPDATE jmeter_ai_platform.users SET username=NEW.username, password_hash=NEW.password_hash, email=NEW.email, phone=NEW.phone, department=NEW.department, description=NEW.description, role=NEW.role, status=NEW.status, last_login_at=NEW.last_login_at, last_login_ip=NEW.last_login_ip, updated_at=NEW.updated_at WHERE id=NEW.id;
    UPDATE playwright_ai_platform.users SET username=NEW.username, password_hash=NEW.password_hash, email=NEW.email, phone=NEW.phone, department=NEW.department, description=NEW.description, role=NEW.role, status=NEW.status, last_login_at=NEW.last_login_at, last_login_ip=NEW.last_login_ip, updated_at=NEW.updated_at WHERE id=NEW.id;
END$$

CREATE TRIGGER trg_auth_users_delete AFTER DELETE ON auth.users
FOR EACH ROW
BEGIN
    DELETE FROM jmeter_ai_platform.users WHERE id=OLD.id;
    DELETE FROM playwright_ai_platform.users WHERE id=OLD.id;
END$$
DELIMITER ;

INSERT IGNORE INTO auth.users (id, username, password_hash, email, role, status) VALUES (1, 'admin', '$2b$12$/bZ.Dfu.ltb7QN2tNwZ62Ot5YrDZYto0qwRYRkKk5hgLnHiDvwMFu', 'admin@ai-platform.com', 'system_admin', 1);
