-- 触发器1: INSERT 同步
-- jmeter: INSERT IGNORE（id冲突时跳过，避免JMeter后端自己INSERT时触发器再插一次）
-- playwright: REPLACE INTO（id冲突时覆盖，确保Portal创建的用户一定同步到Playwright）
USE auth;
DROP TRIGGER IF EXISTS trg_auth_users_insert;
DELIMITER $$
CREATE TRIGGER trg_auth_users_insert AFTER INSERT ON auth.users
FOR EACH ROW
BEGIN
    INSERT IGNORE INTO jmeter_ai_platform.users (id, username, password_hash, email, phone, department, description, role, status, last_login_at, last_login_ip, created_at, updated_at) VALUES (NEW.id, NEW.username, NEW.password_hash, NEW.email, NEW.phone, NEW.department, NEW.description, NEW.role, NEW.status, NEW.last_login_at, NEW.last_login_ip, NEW.created_at, NEW.updated_at);
    REPLACE INTO playwright_ai_platform.users (id, username, password_hash, email, phone, department, description, role, status, last_login_at, last_login_ip, created_at, updated_at) VALUES (NEW.id, NEW.username, NEW.password_hash, NEW.email, NEW.phone, NEW.department, NEW.description, NEW.role, NEW.status, NEW.last_login_at, NEW.last_login_ip, NEW.created_at, NEW.updated_at);
END$$
DELIMITER ;

-- 触发器2: UPDATE 同步
DROP TRIGGER IF EXISTS trg_auth_users_update;
DELIMITER $$
CREATE TRIGGER trg_auth_users_update AFTER UPDATE ON auth.users
FOR EACH ROW
BEGIN
    UPDATE jmeter_ai_platform.users SET username=NEW.username, password_hash=NEW.password_hash, email=NEW.email, phone=NEW.phone, department=NEW.department, description=NEW.description, role=NEW.role, status=NEW.status, last_login_at=NEW.last_login_at, last_login_ip=NEW.last_login_ip, updated_at=NEW.updated_at WHERE id=NEW.id;
    UPDATE playwright_ai_platform.users SET username=NEW.username, password_hash=NEW.password_hash, email=NEW.email, phone=NEW.phone, department=NEW.department, description=NEW.description, role=NEW.role, status=NEW.status, last_login_at=NEW.last_login_at, last_login_ip=NEW.last_login_ip, updated_at=NEW.updated_at WHERE id=NEW.id;
END$$
DELIMITER ;

-- 触发器3: DELETE 同步
DROP TRIGGER IF EXISTS trg_auth_users_delete;
DELIMITER $$
CREATE TRIGGER trg_auth_users_delete AFTER DELETE ON auth.users
FOR EACH ROW
BEGIN
    DELETE FROM jmeter_ai_platform.users WHERE id=OLD.id;
    DELETE FROM playwright_ai_platform.users WHERE id=OLD.id;
END$$
DELIMITER ;

-- 初始化 admin 用户
INSERT IGNORE INTO auth.users (id, username, password_hash, email, role, status) VALUES (1, 'admin', '$2b$12$/bZ.Dfu.ltb7QN2tNwZ62Ot5YrDZYto0qwRYRkKk5hgLnHiDvwMFu', 'admin@ai-platform.com', 'system_admin', 1);
