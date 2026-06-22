"""
Playwright AI 平台 - 数据库模型 (V3 三层架构改造)
基于 SQLAlchemy ORM，兼容 MariaDB 5.5

改造清单（对标 ai-jmeter-platform V3）：
  S0  项目/成员管理: Project, ProjectMember
  S1  环境管理: ApiEnvironment, ApiEnvironmentVariable
  S2  自定义函数: ApiCustomFunction
  S3  脚本标签: ScriptTag + script_tag_links M2M
  S4  PlaywrightScript 改造: +project_id, +environment_id, +tags M2M
     PytestScript 改造: +project_id, +environment_id
  S5  脚本版本: PlaywrightScriptVersion, PytestScriptVersion
  S6  测试报告: ApiTestReport, ApiTestReportDetail
  S7  编排执行: TestSuite, SuiteScript
  S8  PlaywrightTask/PytestTask 状态机改造 (7→9状态)
  S9  任务用例结果: TaskCaseResult
  S10 定时调度: ScheduledTask, TaskExecution
"""
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import text
from datetime import datetime
import json

db = SQLAlchemy()

# ── 状态机异常类 ──
class InvalidStateTransitionError(Exception):
    """禁止的状态转换，用于状态机守卫"""
    pass


# ═══════════════════════════════════════════════════════════════
# S0. 基础设施层 — 项目、成员
# ═══════════════════════════════════════════════════════════════

class Project(db.Model):
    __tablename__ = 'projects'
    id = db.Column(db.BigInteger, primary_key=True, autoincrement=True)
    name = db.Column(db.String(100), nullable=False, unique=True, comment='项目名称')
    description = db.Column(db.Text, comment='项目描述')
    creator_id = db.Column(db.BigInteger, db.ForeignKey('users.id', ondelete='SET NULL'),
                           nullable=True, comment='创建人 ID')
    created_at = db.Column(db.TIMESTAMP, default=db.func.current_timestamp())
    updated_at = db.Column(db.TIMESTAMP, default=db.func.current_timestamp(),
                           onupdate=db.func.current_timestamp())
    creator = db.relationship('User', foreign_keys=[creator_id], lazy='joined')

    def to_dict(self):
        return {
            'id': self.id, 'name': self.name, 'description': self.description,
            'creator_id': self.creator_id,
            'creator_name': self.creator.username if self.creator else None,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
        }


class ProjectMember(db.Model):
    __tablename__ = 'project_members'
    id = db.Column(db.BigInteger, primary_key=True, autoincrement=True)
    project_id = db.Column(db.BigInteger, db.ForeignKey('projects.id', ondelete='CASCADE'),
                           nullable=False, comment='项目 ID')
    user_id = db.Column(db.BigInteger, db.ForeignKey('users.id', ondelete='CASCADE'),
                        nullable=False, comment='用户 ID')
    role = db.Column(db.String(20), default='member', comment='owner/admin/member')
    joined_at = db.Column(db.TIMESTAMP, default=db.func.current_timestamp())
    project = db.relationship('Project', backref=db.backref('members', lazy='dynamic',
                                cascade='all, delete-orphan'))
    user = db.relationship('User', foreign_keys=[user_id], lazy='joined')
    __table_args__ = (db.UniqueConstraint('project_id', 'user_id', name='uq_project_member'),)

    def to_dict(self):
        return {
            'id': self.id, 'project_id': self.project_id, 'user_id': self.user_id,
            'username': self.user.username if self.user else None,
            'role': self.role,
            'joined_at': self.joined_at.isoformat() if self.joined_at else None,
        }


# ═══════════════════════════════════════════════════════════════
# S1. 环境管理
# ═══════════════════════════════════════════════════════════════

class ApiEnvironment(db.Model):
    __tablename__ = 'api_environments'
    id = db.Column(db.BigInteger, primary_key=True, autoincrement=True)
    name = db.Column(db.String(100), nullable=False, comment='环境名称')
    project_id = db.Column(db.BigInteger, db.ForeignKey('projects.id', ondelete='CASCADE'),
                           nullable=False, comment='所属项目')
    base_url = db.Column(db.String(500), default='', comment='基础 URL')
    description = db.Column(db.Text, default='', comment='环境描述')
    is_default = db.Column(db.Boolean, default=False, comment='是否默认环境')
    created_by = db.Column(db.BigInteger, db.ForeignKey('users.id', ondelete='SET NULL'),
                           nullable=True, comment='创建人')
    created_at = db.Column(db.TIMESTAMP, default=db.func.current_timestamp())
    updated_at = db.Column(db.TIMESTAMP, default=db.func.current_timestamp(),
                           onupdate=db.func.current_timestamp())
    project = db.relationship('Project', backref=db.backref('api_environments', lazy='dynamic'))
    creator = db.relationship('User', foreign_keys=[created_by], lazy='joined')

    def to_dict(self):
        return {
            'id': self.id, 'name': self.name, 'project_id': self.project_id,
            'base_url': self.base_url, 'description': self.description,
            'is_default': self.is_default, 'created_by': self.created_by,
            'created_at': self.created_at.isoformat() if self.created_at else None,
        }


class ApiEnvironmentVariable(db.Model):
    __tablename__ = 'api_environment_variables'
    id = db.Column(db.BigInteger, primary_key=True, autoincrement=True)
    environment_id = db.Column(db.BigInteger,
                               db.ForeignKey('api_environments.id', ondelete='CASCADE'),
                               nullable=False, comment='所属环境')
    key = db.Column(db.String(200), nullable=False, comment='变量名')
    value = db.Column(db.Text, default='', comment='变量值')
    description = db.Column(db.Text, default='', comment='变量说明')
    created_at = db.Column(db.TIMESTAMP, default=db.func.current_timestamp())
    environment = db.relationship('ApiEnvironment',
                                  backref=db.backref('variables', lazy='dynamic',
                                  cascade='all, delete-orphan'))

    def to_dict(self):
        return {'id': self.id, 'environment_id': self.environment_id,
                'key': self.key, 'value': self.value, 'description': self.description}


# ═══════════════════════════════════════════════════════════════
# S2. 自定义函数
# ═══════════════════════════════════════════════════════════════

class ApiCustomFunction(db.Model):
    __tablename__ = 'api_custom_functions'
    id = db.Column(db.BigInteger, primary_key=True, autoincrement=True)
    name = db.Column(db.String(100), nullable=False, comment='函数名称')
    code = db.Column(db.Text, nullable=False, comment='Python 函数体')
    description = db.Column(db.Text, default='', comment='函数描述')
    project_id = db.Column(db.BigInteger, db.ForeignKey('projects.id', ondelete='CASCADE'),
                           nullable=False, comment='所属项目')
    is_active = db.Column(db.Boolean, default=True, comment='是否启用')
    created_by = db.Column(db.BigInteger, db.ForeignKey('users.id', ondelete='SET NULL'),
                           nullable=True, comment='创建人')
    created_at = db.Column(db.TIMESTAMP, default=db.func.current_timestamp())
    updated_at = db.Column(db.TIMESTAMP, default=db.func.current_timestamp(),
                           onupdate=db.func.current_timestamp())
    project = db.relationship('Project', backref=db.backref('api_custom_functions', lazy='dynamic'))
    creator = db.relationship('User', foreign_keys=[created_by], lazy='joined')
    __table_args__ = (db.UniqueConstraint('name', 'project_id', name='uq_func_name_project'),)

    def to_dict(self):
        return {
            'id': self.id, 'name': self.name, 'code': self.code,
            'description': self.description, 'project_id': self.project_id,
            'is_active': self.is_active, 'created_by': self.created_by,
            'created_at': self.created_at.isoformat() if self.created_at else None,
        }


# ═══════════════════════════════════════════════════════════════
# S3. 脚本标签
# ═══════════════════════════════════════════════════════════════

class ScriptTag(db.Model):
    __tablename__ = 'script_tags'
    id = db.Column(db.BigInteger, primary_key=True, autoincrement=True)
    name = db.Column(db.String(50), nullable=False, comment='标签名称')
    color = db.Column(db.String(20), default='#1890ff', comment='标签颜色')
    project_id = db.Column(db.BigInteger, db.ForeignKey('projects.id', ondelete='CASCADE'),
                           nullable=False, comment='所属项目')
    created_by = db.Column(db.BigInteger, db.ForeignKey('users.id', ondelete='SET NULL'),
                           nullable=True, comment='创建人')
    created_at = db.Column(db.TIMESTAMP, default=db.func.current_timestamp())
    project = db.relationship('Project', backref=db.backref('script_tags', lazy='dynamic'))
    creator = db.relationship('User', foreign_keys=[created_by], lazy='joined')
    __table_args__ = (db.UniqueConstraint('name', 'project_id', name='uq_tag_name_project'),)

    def to_dict(self):
        return {'id': self.id, 'name': self.name, 'color': self.color,
                'project_id': self.project_id, 'created_by': self.created_by}


# M2M: Playwright 脚本 ↔ 标签
script_tag_links = db.Table('script_tag_links',
    db.Column('script_id', db.BigInteger, db.ForeignKey('playwright_scripts.id', ondelete='CASCADE'),
              primary_key=True),
    db.Column('tag_id', db.BigInteger, db.ForeignKey('script_tags.id', ondelete='CASCADE'),
              primary_key=True),
)


# ============================================================
# 1. 系统配置表 (system_configs)
# ============================================================
class SystemConfig(db.Model):
    __tablename__ = 'system_configs'

    id = db.Column(db.BigInteger, primary_key=True, autoincrement=True)
    config_key = db.Column(db.String(100), nullable=False, unique=True, comment='配置项键名')
    config_value = db.Column(db.Text, comment='配置项值')
    config_type = db.Column(db.String(20), default='string', comment='值类型')
    category = db.Column(db.String(50), default='general', comment='配置分类')
    description = db.Column(db.String(255), comment='配置说明')
    is_encrypted = db.Column(db.Boolean, default=False, comment='是否加密存储')
    is_editable = db.Column(db.Boolean, default=True, comment='是否可编辑')
    created_at = db.Column(db.TIMESTAMP, default=db.func.current_timestamp())
    updated_at = db.Column(db.TIMESTAMP, default=db.func.current_timestamp(), onupdate=db.func.current_timestamp())

    def to_dict(self):
        return {
            'id': self.id,
            'config_key': self.config_key,
            'config_value': self.config_value,
            'config_type': self.config_type,
            'category': self.category,
            'description': self.description,
            'is_encrypted': self.is_encrypted,
            'is_editable': self.is_editable
        }

# ============================================================
# 2. 用户表 (users)
# ============================================================
class User(db.Model):
    __tablename__ = 'users'

    id = db.Column(db.BigInteger, primary_key=True, autoincrement=True)
    username = db.Column(db.String(50), nullable=False, unique=True, comment='用户名')
    password_hash = db.Column(db.String(255), nullable=False, comment='密码哈希')
    email = db.Column(db.String(100), comment='邮箱')
    phone = db.Column(db.String(20), comment='手机号')
    department = db.Column(db.String(50), comment='部门/团队')
    description = db.Column(db.String(255), comment='用户备注')
    role = db.Column(db.String(30), default='test_engineer', comment='角色代码')
    status = db.Column(db.Boolean, default=True, comment='状态: 1启用 0禁用')
    last_login_at = db.Column(db.DateTime, comment='最后登录时间')
    last_login_ip = db.Column(db.String(50), comment='最后登录IP')
    created_at = db.Column(db.TIMESTAMP, default=db.func.current_timestamp())
    updated_at = db.Column(db.TIMESTAMP, default=db.func.current_timestamp(), onupdate=db.func.current_timestamp())

    def to_dict(self):
        return {
            'id': self.id,
            'username': self.username,
            'email': self.email,
            'phone': self.phone,
            'department': self.department,
            'description': self.description,
            'role': self.role,
            'status': self.status,
            'last_login_at': self.last_login_at.isoformat() if self.last_login_at else None,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }


# ============================================================
# S4. Playwright 脚本表 (playwright_scripts) — 改造: +project_id, +environment_id, +tags M2M
# ============================================================
class PlaywrightScript(db.Model):
    __tablename__ = 'playwright_scripts'

    id = db.Column(db.BigInteger, primary_key=True, autoincrement=True)
    script_id = db.Column(db.String(64), nullable=False, unique=True, comment='脚本唯一标识')
    name = db.Column(db.String(255), nullable=False, comment='脚本名称')
    description = db.Column(db.Text, comment='脚本描述')
    content = db.Column(db.Text, comment='脚本内容')
    file_path = db.Column(db.String(500), comment='文件路径')
    file_size = db.Column(db.BigInteger, default=0, comment='文件大小')
    requirement = db.Column(db.Text, comment='生成需求')
    model_used = db.Column(db.String(100), default='deepseek-v4-pro', comment='AI 模型')
    generation_time = db.Column(db.Integer, default=0, comment='生成耗时 ms')
    status = db.Column(db.String(20), default='generated', comment='脚本状态: generated/deleted')
    # 新增 FK
    project_id = db.Column(db.BigInteger, db.ForeignKey('projects.id', ondelete='SET NULL'),
                           nullable=True, comment='所属项目 (NULL=向后兼容)')
    environment_id = db.Column(db.BigInteger,
                               db.ForeignKey('api_environments.id', ondelete='SET NULL'),
                               nullable=True, comment='默认执行环境')
    # 保留旧字段用于迁移过渡
    tags = db.Column(db.Text, comment='[DEPRECATED] 标签 JSON, 迁移至 script_tag_links')
    browser = db.Column(db.String(20), default='chromium', comment='默认浏览器')
    headless = db.Column(db.Boolean, default=True, comment='默认无头模式')
    viewport = db.Column(db.String(20), default='1280x720', comment='默认视口尺寸')
    timeout = db.Column(db.Integer, default=30000, comment='默认超时 ms')
    test_type = db.Column(db.String(20), default='ui', comment='默认测试类型')
    created_by = db.Column(db.BigInteger, comment='创建用户 ID')
    created_at = db.Column(db.TIMESTAMP, default=db.func.current_timestamp())
    updated_at = db.Column(db.TIMESTAMP, default=db.func.current_timestamp(), onupdate=db.func.current_timestamp())

    # relationships
    project = db.relationship('Project', backref=db.backref('playwright_scripts', lazy='dynamic'))
    environment = db.relationship('ApiEnvironment', foreign_keys=[environment_id], lazy='joined')
    tag_objects = db.relationship('ScriptTag', secondary=script_tag_links,
                                   backref=db.backref('scripts', lazy='dynamic'), lazy='joined')

    def to_dict(self):
        return {
            'id': self.id, 'script_id': self.script_id, 'name': self.name,
            'description': self.description, 'project_id': self.project_id,
            'environment_id': self.environment_id,
            'environment_name': self.environment.name if self.environment else None,
            'model_used': self.model_used, 'status': self.status,
            'browser': self.browser, 'headless': self.headless,
            'viewport': self.viewport, 'timeout': self.timeout,
            'test_type': self.test_type,
            'tags': [{'id': t.id, 'name': t.name, 'color': t.color} for t in self.tag_objects],
            'created_at': self.created_at.isoformat() if self.created_at else None
        }

# ============================================================
# S5. Playwright 脚本版本表 (playwright_script_versions)
# ============================================================
class PlaywrightScriptVersion(db.Model):
    __tablename__ = 'playwright_script_versions'
    id = db.Column(db.BigInteger, primary_key=True, autoincrement=True)
    version_id = db.Column(db.String(64), nullable=False, unique=True, comment='版本唯一标识')
    script_id = db.Column(db.BigInteger, db.ForeignKey('playwright_scripts.id', ondelete='CASCADE'),
                          nullable=False, comment='关联脚本 ID')
    version_number = db.Column(db.Integer, default=1)
    content = db.Column(db.Text, comment='该版本的脚本内容')
    file_path = db.Column(db.String(500))
    file_size = db.Column(db.BigInteger, default=0)
    change_log = db.Column(db.Text)
    model_used = db.Column(db.String(100), default='deepseek-v4-pro')
    generation_time = db.Column(db.Integer, default=0)
    created_by = db.Column(db.BigInteger)
    created_at = db.Column(db.TIMESTAMP, default=db.func.current_timestamp())
    script = db.relationship('PlaywrightScript', backref=db.backref('versions', lazy='dynamic',
                             cascade='all, delete-orphan'))
    __table_args__ = (db.UniqueConstraint('script_id', 'version_number', name='uq_pw_script_version'),)
    def to_dict(self):
        return {
            'id': self.id, 'version_id': self.version_id, 'script_id': self.script_id,
            'version_number': self.version_number, 'content': self.content,
            'file_path': self.file_path, 'file_size': self.file_size,
            'change_log': self.change_log, 'model_used': self.model_used,
            'generation_time': self.generation_time, 'created_by': self.created_by,
            'created_at': self.created_at.isoformat() if self.created_at else None,
        }

# ============================================================
# S6. 测试报告 (api_test_reports + api_test_report_details)
# ============================================================
class ApiTestReport(db.Model):
    __tablename__ = 'api_test_reports'
    id = db.Column(db.BigInteger, primary_key=True, autoincrement=True)
    report_id = db.Column(db.String(64), nullable=False, unique=True)
    name = db.Column(db.String(200), nullable=False)
    script_id = db.Column(db.BigInteger, db.ForeignKey('playwright_scripts.id', ondelete='CASCADE'), nullable=False)
    task_id = db.Column(db.String(64), index=True)
    status = db.Column(db.String(20), default='pending')
    success_count = db.Column(db.Integer, default=0)
    fail_count = db.Column(db.Integer, default=0)
    error_count = db.Column(db.Integer, default=0)
    duration = db.Column(db.Float, default=0)
    start_time = db.Column(db.DateTime)
    end_time = db.Column(db.DateTime)
    summary = db.Column(db.JSON)
    environment_id = db.Column(db.BigInteger, db.ForeignKey('api_environments.id', ondelete='SET NULL'), nullable=True)
    executed_by = db.Column(db.BigInteger, db.ForeignKey('users.id', ondelete='SET NULL'), nullable=True)
    created_at = db.Column(db.TIMESTAMP, default=db.func.current_timestamp())
    script = db.relationship('PlaywrightScript', backref=db.backref('api_test_reports', lazy='dynamic'))
    environment = db.relationship('ApiEnvironment', foreign_keys=[environment_id], lazy='joined')
    executor = db.relationship('User', foreign_keys=[executed_by], lazy='joined')
    def to_dict(self):
        return {
            'id': self.id, 'report_id': self.report_id, 'name': self.name,
            'script_id': self.script_id, 'task_id': self.task_id, 'status': self.status,
            'success_count': self.success_count, 'fail_count': self.fail_count,
            'error_count': self.error_count, 'duration': self.duration,
            'start_time': self.start_time.isoformat() if self.start_time else None,
            'end_time': self.end_time.isoformat() if self.end_time else None,
            'environment_id': self.environment_id,
            'created_at': self.created_at.isoformat() if self.created_at else None,
        }

class ApiTestReportDetail(db.Model):
    __tablename__ = 'api_test_report_details'
    id = db.Column(db.BigInteger, primary_key=True, autoincrement=True)
    report_id = db.Column(db.BigInteger, db.ForeignKey('api_test_reports.id', ondelete='CASCADE'), nullable=False)
    step_name = db.Column(db.String(200))
    success = db.Column(db.Boolean, default=True)
    elapsed = db.Column(db.Float, default=0)
    request = db.Column(db.JSON)
    response = db.Column(db.JSON)
    validators = db.Column(db.JSON)
    extracted_variables = db.Column(db.JSON)
    attachment = db.Column(db.Text)
    report = db.relationship('ApiTestReport', backref=db.backref('details', lazy='dynamic', cascade='all, delete-orphan'))
    def to_dict(self):
        return {
            'id': self.id, 'report_id': self.report_id, 'step_name': self.step_name,
            'success': self.success, 'elapsed': self.elapsed,
            'request': self.request, 'response': self.response,
            'validators': self.validators, 'extracted_variables': self.extracted_variables,
        }

# ============================================================
# S7. 测试套件 (test_suites + suite_scripts)
# ============================================================
class TestSuite(db.Model):
    __tablename__ = 'test_suites'
    id = db.Column(db.BigInteger, primary_key=True, autoincrement=True)
    suite_id = db.Column(db.String(64), nullable=False, unique=True)
    name = db.Column(db.String(255), nullable=False)
    description = db.Column(db.Text)
    project_id = db.Column(db.BigInteger, db.ForeignKey('projects.id', ondelete='CASCADE'), nullable=False)
    fail_fast = db.Column(db.Boolean, default=False)
    priority = db.Column(db.String(2), default='P2')
    created_by = db.Column(db.BigInteger, db.ForeignKey('users.id', ondelete='SET NULL'), nullable=True)
    created_at = db.Column(db.TIMESTAMP, default=db.func.current_timestamp())
    updated_at = db.Column(db.TIMESTAMP, default=db.func.current_timestamp(), onupdate=db.func.current_timestamp())
    project = db.relationship('Project', backref=db.backref('test_suites', lazy='dynamic'))
    creator = db.relationship('User', foreign_keys=[created_by], lazy='joined')
    __table_args__ = (db.UniqueConstraint('name', 'project_id', name='uq_suite_name_project'),)
    def to_dict(self):
        return {
            'id': self.id, 'suite_id': self.suite_id, 'name': self.name,
            'description': self.description, 'project_id': self.project_id,
            'fail_fast': self.fail_fast, 'priority': self.priority,
            'created_by': self.created_by,
            'created_at': self.created_at.isoformat() if self.created_at else None,
        }

class SuiteScript(db.Model):
    __tablename__ = 'suite_scripts'
    id = db.Column(db.BigInteger, primary_key=True, autoincrement=True)
    suite_id = db.Column(db.BigInteger, db.ForeignKey('test_suites.id', ondelete='CASCADE'), nullable=False)
    script_id = db.Column(db.BigInteger, db.ForeignKey('playwright_scripts.id', ondelete='CASCADE'), nullable=False)
    version_id = db.Column(db.BigInteger, db.ForeignKey('playwright_script_versions.id', ondelete='SET NULL'), nullable=True)
    order = db.Column(db.Integer, default=0)
    browser = db.Column(db.String(20), default='chromium')
    headless = db.Column(db.Boolean, default=True)
    viewport = db.Column(db.String(20), default='1280x720')
    timeout = db.Column(db.Integer, default=30000)
    created_at = db.Column(db.TIMESTAMP, default=db.func.current_timestamp())
    suite = db.relationship('TestSuite', backref=db.backref('scripts', lazy='dynamic', cascade='all, delete-orphan'))
    script = db.relationship('PlaywrightScript', lazy='joined')
    version = db.relationship('PlaywrightScriptVersion', lazy='joined')
    __table_args__ = (db.UniqueConstraint('suite_id', 'script_id', name='uq_suite_script'),)
    def to_dict(self):
        return {
            'id': self.id, 'suite_id': self.suite_id, 'script_id': self.script_id,
            'script_name': self.script.name if self.script else None,
            'version_id': self.version_id,
            'version_number': self.version.version_number if self.version else None,
            'order': self.order, 'browser': self.browser,
            'headless': self.headless, 'viewport': self.viewport, 'timeout': self.timeout,
        }


# ============================================================
# S8. PlaywrightTask 状态机改造 (7→9状态)
#     pending→validating→running→analyzing→reporting→completed/failed/stopped/stalled
# ============================================================
class PlaywrightTask(db.Model):
    __tablename__ = 'playwright_tasks'

    # ═══ 合法状态转移矩阵（已对齐实际代码使用的转换路径） ═══
    # 注意: validating/analyzing/reporting 为预留中间态，当前执行流程直接 pending→running→terminal
    VALID_TRANSITIONS = {
        None: {'pending'},
        'pending': {'validating', 'running', 'failed', 'stopped'},
        'validating': {'running', 'failed', 'stopped'},
        'running': {'analyzing', 'reporting', 'completed', 'failed', 'stopped', 'stalled', 'error', 'timeout'},
        'analyzing': {'reporting', 'failed', 'stopped'},
        'reporting': {'completed', 'failed', 'stopped'},
        'completed': set(),
        'failed': set(),
        'stopped': set(),
        'stalled': set(),
        'error': set(),
        'timeout': set(),
    }
    ACTIVE_STATUSES = {'pending', 'validating', 'running', 'analyzing', 'reporting', 'stalled'}
    TERMINAL_STATUSES = {'completed', 'failed', 'stopped', 'stalled', 'error', 'timeout'}

    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('validating', 'Validating'),
        ('running', 'Running'),
        ('analyzing', 'Analyzing'),
        ('reporting', 'Reporting'),
        ('completed', 'Completed'),
        ('failed', 'Failed'),
        ('stopped', 'Stopped'),
        ('stalled', 'Stalled'),
        ('error', 'Error'),
        ('timeout', 'Timeout'),
    ]

    id = db.Column(db.BigInteger, primary_key=True, autoincrement=True)
    task_id = db.Column(db.String(64), nullable=False, unique=True, comment='任务唯一标识')
    task_name = db.Column(db.String(255), nullable=False, comment='任务名称')
    script_id = db.Column(db.String(64), nullable=True, comment='[单脚本] 脚本 ID')
    script_name = db.Column(db.String(255), comment='脚本名称')
    # 新增 FK
    suite_id = db.Column(db.BigInteger, db.ForeignKey('test_suites.id', ondelete='SET NULL'),
                        nullable=True, comment='[套件] 关联套件')
    environment_id = db.Column(db.BigInteger,
                               db.ForeignKey('api_environments.id', ondelete='SET NULL'),
                               nullable=True, comment='执行环境')
    status = db.Column(db.String(20), default='pending', comment='9状态')
    progress = db.Column(db.Integer, default=0, comment='进度%')
    message = db.Column(db.String(500), comment='状态消息')
    browser = db.Column(db.String(20), default='chromium', comment='浏览器')
    headless = db.Column(db.Boolean, default=True, comment='无头模式')
    viewport = db.Column(db.String(20), default='1280x720', comment='视口尺寸')
    timeout = db.Column(db.Integer, default=30000, comment='超时 ms')
    test_type = db.Column(db.String(20), default='ui', comment='测试类型')
    result_path = db.Column(db.String(500), comment='结果报告路径')
    duration = db.Column(db.Integer, default=0, comment='执行耗时 秒')
    start_time = db.Column(db.DateTime, comment='开始时间')
    end_time = db.Column(db.DateTime, comment='结束时间')
    last_heartbeat = db.Column(db.DateTime, comment='最后心跳时间')
    last_result = db.Column(db.Text, comment='执行结果摘要')
    last_run_at = db.Column(db.DateTime, comment='执行时间')
    error_type = db.Column(db.String(50), comment='错误类型')
    error_message = db.Column(db.Text, comment='错误详情')
    created_by = db.Column(db.BigInteger, comment='创建用户 ID')
    created_at = db.Column(db.TIMESTAMP, default=db.func.current_timestamp())
    updated_at = db.Column(db.TIMESTAMP, default=db.func.current_timestamp(), onupdate=db.func.current_timestamp())

    suite = db.relationship('TestSuite', foreign_keys=[suite_id], lazy='joined')
    environment = db.relationship('ApiEnvironment', foreign_keys=[environment_id], lazy='joined')

    def transition_to(self, status, progress=None, message=None, error_message=None, commit=True):
        allowed = self.VALID_TRANSITIONS.get(self.status, set())
        if status not in allowed:
            raise InvalidStateTransitionError(
                f"Cannot transition PlaywrightTask from '{self.status}' to '{status}'. "
                f"Allowed: {sorted(allowed)}"
            )
        self.status = status
        if progress is not None:
            self.progress = progress
        if message is not None:
            self.message = message[:500] if message else None
        if error_message is not None:
            self.error_message = error_message
        if status in self.TERMINAL_STATUSES:
            self.end_time = datetime.now()
            if self.start_time:
                self.duration = int((self.end_time - self.start_time).total_seconds())
        update_fields = ['status', 'updated_at']
        if progress is not None:
            update_fields.append('progress')
        if message is not None:
            update_fields.append('message')
        if error_message is not None:
            update_fields.append('error_message')
        if status in self.TERMINAL_STATUSES:
            update_fields.extend(['end_time', 'duration'])
        db.session.add(self)
        if commit:
            db.session.commit()
        return self

    def can_stop(self):
        return self.status in ('pending', 'validating', 'running', 'analyzing', 'reporting')

    # ═══ 向后兼容包装 (旧代码调用 start/complete/fail/cancel) ═══
    def start(self):
        """pending → running (向后兼容快捷路径)"""
        self.transition_to('running')

    def complete(self):
        """running → completed"""
        self.transition_to('completed')

    def fail(self, error_message=None):
        """当前状态 → failed"""
        self.transition_to('failed', error_message=error_message)

    def cancel(self):
        """当前状态 → stopped"""
        self.transition_to('stopped')

    def mark_error(self, error_message=None):
        """当前状态 → error"""
        self.transition_to('error', error_message=error_message)

    def mark_timeout(self):
        """当前状态 → timeout"""
        self.transition_to('timeout')

    def to_dict(self):
        return {
            'id': self.id, 'task_id': self.task_id, 'task_name': self.task_name,
            'script_id': self.script_id, 'suite_id': self.suite_id,
            'suite_name': self.suite.name if self.suite else None,
            'environment_id': self.environment_id,
            'environment_name': self.environment.name if self.environment else None,
            'status': self.status, 'progress': self.progress, 'message': self.message,
            'browser': self.browser, 'headless': self.headless,
            'duration': self.duration, 'test_type': self.test_type,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }


# ============================================================
# S8b. PytestTask 状态机改造 (7→9状态)
# ============================================================
class PytestTask(db.Model):
    __tablename__ = 'pytest_tasks'

    # ═══ 合法状态转移矩阵（已对齐实际代码转换路径） ═══
    VALID_TRANSITIONS = {
        None: {'pending'},
        'pending': {'validating', 'running', 'failed', 'stopped'},
        'validating': {'running', 'failed', 'stopped'},
        'running': {'analyzing', 'reporting', 'completed', 'failed', 'stopped', 'stalled', 'error', 'timeout'},
        'analyzing': {'reporting', 'failed', 'stopped'},
        'reporting': {'completed', 'failed', 'stopped'},
        'completed': set(),
        'failed': set(),
        'stopped': set(),
        'stalled': set(),
        'error': set(),
        'timeout': set(),
    }
    ACTIVE_STATUSES = {'pending', 'validating', 'running', 'analyzing', 'reporting', 'stalled'}
    TERMINAL_STATUSES = {'completed', 'failed', 'stopped', 'stalled', 'error', 'timeout'}

    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('validating', 'Validating'),
        ('running', 'Running'),
        ('analyzing', 'Analyzing'),
        ('reporting', 'Reporting'),
        ('completed', 'Completed'),
        ('failed', 'Failed'),
        ('stopped', 'Stopped'),
        ('stalled', 'Stalled'),
        ('error', 'Error'),
        ('timeout', 'Timeout'),
    ]

    id = db.Column(db.BigInteger, primary_key=True, autoincrement=True)
    task_id = db.Column(db.String(64), nullable=False, unique=True, comment='任务唯一标识')
    task_name = db.Column(db.String(255), nullable=False, comment='任务名称')
    script_id = db.Column(db.String(64), nullable=True, comment='关联脚本ID')
    script_name = db.Column(db.String(255), comment='脚本名称')
    suite_id = db.Column(db.BigInteger, db.ForeignKey('test_suites.id', ondelete='SET NULL'),
                        nullable=True, comment='关联套件')
    environment_id = db.Column(db.BigInteger,
                               db.ForeignKey('api_environments.id', ondelete='SET NULL'),
                               nullable=True, comment='执行环境')
    status = db.Column(db.String(20), default='pending', comment='9状态')
    progress = db.Column(db.Integer, default=0, comment='进度%')
    message = db.Column(db.String(500), comment='状态消息')
    result_path = db.Column(db.String(500), comment='结果文件路径')
    result_content = db.Column(db.Text, comment='结果内容')
    duration = db.Column(db.Integer, default=0, comment='执行耗时 秒')
    start_time = db.Column(db.DateTime, comment='开始时间')
    end_time = db.Column(db.DateTime, comment='结束时间')
    last_heartbeat = db.Column(db.DateTime, comment='最后心跳时间')
    pytest_args = db.Column(db.String(500), comment='pytest 参数')
    error_type = db.Column(db.String(50), comment='错误类型')
    error_message = db.Column(db.Text, comment='错误详情')
    created_by = db.Column(db.BigInteger, comment='创建用户 ID')
    created_at = db.Column(db.TIMESTAMP, default=db.func.current_timestamp())
    updated_at = db.Column(db.TIMESTAMP, default=db.func.current_timestamp(), onupdate=db.func.current_timestamp())

    suite = db.relationship('TestSuite', foreign_keys=[suite_id], lazy='joined')
    environment = db.relationship('ApiEnvironment', foreign_keys=[environment_id], lazy='joined')

    def transition_to(self, status, progress=None, message=None, error_message=None, commit=True):
        allowed = self.VALID_TRANSITIONS.get(self.status, set())
        if status not in allowed:
            raise InvalidStateTransitionError(
                f"Cannot transition PytestTask from '{self.status}' to '{status}'. "
                f"Allowed: {sorted(allowed)}"
            )
        self.status = status
        if progress is not None:
            self.progress = progress
        if message is not None:
            self.message = message[:500] if message else None
        if error_message is not None:
            self.error_message = error_message
        if status in self.TERMINAL_STATUSES:
            self.end_time = datetime.now()
            if self.start_time:
                self.duration = int((self.end_time - self.start_time).total_seconds())
        update_fields = ['status', 'updated_at']
        if progress is not None:
            update_fields.append('progress')
        if message is not None:
            update_fields.append('message')
        if error_message is not None:
            update_fields.append('error_message')
        if status in self.TERMINAL_STATUSES:
            update_fields.extend(['end_time', 'duration'])
        db.session.add(self)
        if commit:
            db.session.commit()
        return self

    def can_stop(self):
        return self.status in ('pending', 'validating', 'running', 'analyzing', 'reporting')

    # ═══ 向后兼容包装 (旧代码调用 start/complete/fail/cancel) ═══
    def start(self):
        """pending → running (向后兼容快捷路径)"""
        self.transition_to('running')

    def complete(self):
        """running → completed"""
        self.transition_to('completed')

    def fail(self, error_message=None):
        """当前状态 → failed"""
        self.transition_to('failed', error_message=error_message)

    def cancel(self):
        """当前状态 → stopped"""
        self.transition_to('stopped')

    def to_dict(self):
        return {
            'id': self.id, 'task_id': self.task_id, 'task_name': self.task_name,
            'script_id': self.script_id, 'suite_id': self.suite_id,
            'suite_name': self.suite.name if self.suite else None,
            'environment_id': self.environment_id,
            'environment_name': self.environment.name if self.environment else None,
            'status': self.status, 'progress': self.progress, 'message': self.message,
            'duration': self.duration, 'pytest_args': self.pytest_args,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }


# ============================================================
# S9. 任务用例结果 (task_case_results)
# ============================================================
class TaskCaseResult(db.Model):
    __tablename__ = 'task_case_results'
    id = db.Column(db.BigInteger, primary_key=True, autoincrement=True)
    task_id = db.Column(db.String(64), index=True, comment='关联任务 task_id')
    script_id = db.Column(db.BigInteger, db.ForeignKey('playwright_scripts.id', ondelete='CASCADE'), nullable=False)
    status = db.Column(db.String(20), default='pending', comment='pending/running/success/failure/error/skipped')
    start_time = db.Column(db.DateTime, nullable=True)
    end_time = db.Column(db.DateTime, nullable=True)
    duration = db.Column(db.Float, default=0)
    error_message = db.Column(db.Text)
    report_id = db.Column(db.BigInteger, db.ForeignKey('api_test_reports.id', ondelete='SET NULL'), nullable=True)
    script = db.relationship('PlaywrightScript', lazy='joined')
    report = db.relationship('ApiTestReport', lazy='joined')
    def to_dict(self):
        return {
            'id': self.id, 'task_id': self.task_id, 'script_id': self.script_id,
            'script_name': self.script.name if self.script else None, 'status': self.status,
            'start_time': self.start_time.isoformat() if self.start_time else None,
            'end_time': self.end_time.isoformat() if self.end_time else None,
            'duration': self.duration, 'error_message': self.error_message,
            'report_id': self.report_id,
        }


# ============================================================
# S10. 定时调度 (scheduled_tasks + task_execution_records)
# ============================================================
class ScheduledTask(db.Model):
    __tablename__ = 'scheduled_tasks'
    id = db.Column(db.BigInteger, primary_key=True, autoincrement=True)
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text, default='')
    project_id = db.Column(db.BigInteger, db.ForeignKey('projects.id', ondelete='CASCADE'), nullable=False)
    suite_id = db.Column(db.BigInteger, db.ForeignKey('test_suites.id', ondelete='CASCADE'), nullable=False)
    environment_id = db.Column(db.BigInteger, db.ForeignKey('api_environments.id', ondelete='SET NULL'), nullable=True)
    schedule_type = db.Column(db.String(20), default='daily', comment='once/hourly/daily/weekly')
    cron_config = db.Column(db.JSON, default=dict)
    retry_enabled = db.Column(db.Boolean, default=False)
    retry_count = db.Column(db.Integer, default=3)
    retry_interval = db.Column(db.Integer, default=2)
    status = db.Column(db.String(20), default='disabled')
    celery_task_id = db.Column(db.String(255), default='')
    creator_id = db.Column(db.BigInteger, db.ForeignKey('users.id', ondelete='SET NULL'), nullable=True)
    last_run_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.TIMESTAMP, default=db.func.current_timestamp())
    updated_at = db.Column(db.TIMESTAMP, default=db.func.current_timestamp(), onupdate=db.func.current_timestamp())
    project = db.relationship('Project', backref=db.backref('scheduled_tasks', lazy='dynamic'))
    suite = db.relationship('TestSuite', lazy='joined')
    creator = db.relationship('User', foreign_keys=[creator_id], lazy='joined')
    environment = db.relationship('ApiEnvironment', foreign_keys=[environment_id], lazy='joined')
    def to_dict(self):
        return {
            'id': self.id, 'name': self.name, 'description': self.description,
            'project_id': self.project_id, 'suite_id': self.suite_id,
            'suite_name': self.suite.name if self.suite else None,
            'environment_id': self.environment_id,
            'schedule_type': self.schedule_type, 'cron_config': self.cron_config,
            'retry_enabled': self.retry_enabled, 'retry_count': self.retry_count,
            'retry_interval': self.retry_interval, 'status': self.status,
            'celery_task_id': self.celery_task_id, 'creator_id': self.creator_id,
            'last_run_at': self.last_run_at.isoformat() if self.last_run_at else None,
            'created_at': self.created_at.isoformat() if self.created_at else None,
        }


class TaskExecution(db.Model):
    __tablename__ = 'task_execution_records'
    id = db.Column(db.BigInteger, primary_key=True, autoincrement=True)
    execution_id = db.Column(db.String(64), nullable=False, unique=True)
    scheduled_task_id = db.Column(db.BigInteger, db.ForeignKey('scheduled_tasks.id', ondelete='CASCADE'), nullable=False)
    trigger_type = db.Column(db.String(20), default='scheduled', comment='scheduled/manual/api')
    status = db.Column(db.String(20), default='running')
    test_task_id = db.Column(db.String(64), index=True)
    started_at = db.Column(db.DateTime, default=datetime.now)
    finished_at = db.Column(db.DateTime, nullable=True)
    log = db.Column(db.Text, default='')
    error_message = db.Column(db.Text, default='')
    celery_task_id = db.Column(db.String(255), default='')
    scheduled_task = db.relationship('ScheduledTask', backref=db.backref('executions', lazy='dynamic', cascade='all, delete-orphan'))
    def to_dict(self):
        return {
            'id': self.id, 'execution_id': self.execution_id,
            'scheduled_task_id': self.scheduled_task_id, 'trigger_type': self.trigger_type,
            'status': self.status, 'test_task_id': self.test_task_id,
            'started_at': self.started_at.isoformat() if self.started_at else None,
            'finished_at': self.finished_at.isoformat() if self.finished_at else None,
            'error_message': self.error_message, 'celery_task_id': self.celery_task_id,
        }
    @property
    def duration_display(self):
        if not self.finished_at or not self.started_at:
            return '—'
        delta = self.finished_at - self.started_at
        total = int(delta.total_seconds())
        if total < 60:
            return f'{total}s'
        m, s = divmod(total, 60)
        if m < 60:
            return f'{m}m {s}s'
        h, m = divmod(m, 60)
        return f'{h}h {m}m {s}s'


# ============================================================
# Pytest 脚本表 (pytest_scripts) — 改造: +project_id, +environment_id
# ============================================================
class PytestScript(db.Model):
    __tablename__ = 'pytest_scripts'

    id = db.Column(db.BigInteger, primary_key=True, autoincrement=True)
    script_id = db.Column(db.String(64), nullable=False, unique=True, comment='脚本唯一标识')
    name = db.Column(db.String(255), nullable=False, comment='脚本名称')
    description = db.Column(db.Text, comment='脚本描述')
    content = db.Column(db.Text, comment='测试代码内容')
    script_path = db.Column(db.String(500), comment='脚本保存路径')
    status = db.Column(db.String(20), default='generated', comment='脚本状态: generated/deleted')
    model_used = db.Column(db.String(100), comment='AI 模型')
    generation_time = db.Column(db.Integer, default=0, comment='生成耗时 ms')
    # 新增 FK
    project_id = db.Column(db.BigInteger, db.ForeignKey('projects.id', ondelete='SET NULL'),
                           nullable=True, comment='所属项目')
    environment_id = db.Column(db.BigInteger,
                               db.ForeignKey('api_environments.id', ondelete='SET NULL'),
                               nullable=True, comment='默认执行环境')
    created_by = db.Column(db.BigInteger, comment='创建用户 ID')
    created_at = db.Column(db.TIMESTAMP, default=db.func.current_timestamp())
    updated_at = db.Column(db.TIMESTAMP, default=db.func.current_timestamp(), onupdate=db.func.current_timestamp())

    project = db.relationship('Project', backref=db.backref('pytest_scripts', lazy='dynamic'))
    environment = db.relationship('ApiEnvironment', foreign_keys=[environment_id], lazy='joined')

    def to_dict(self):
        return {
            'script_id': self.script_id, 'name': self.name, 'status': self.status,
            'model_used': self.model_used, 'project_id': self.project_id,
            'environment_id': self.environment_id,
            'environment_name': self.environment.name if self.environment else None,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }


# ============================================================
# Pytest 脚本版本表 (pytest_script_versions)
# ============================================================
class PytestScriptVersion(db.Model):
    __tablename__ = 'pytest_script_versions'
    id = db.Column(db.BigInteger, primary_key=True, autoincrement=True)
    version_id = db.Column(db.String(64), nullable=False, unique=True, comment='版本唯一标识')
    script_id = db.Column(db.BigInteger, db.ForeignKey('pytest_scripts.id', ondelete='CASCADE'),
                          nullable=False, comment='关联脚本 ID')
    version_number = db.Column(db.Integer, default=1)
    content = db.Column(db.Text, comment='该版本的测试代码')
    script_path = db.Column(db.String(500))
    file_size = db.Column(db.BigInteger, default=0)
    change_log = db.Column(db.Text)
    model_used = db.Column(db.String(100), default='deepseek-v4-pro')
    generation_time = db.Column(db.Integer, default=0)
    created_by = db.Column(db.BigInteger)
    created_at = db.Column(db.TIMESTAMP, default=db.func.current_timestamp())
    script = db.relationship('PytestScript', backref=db.backref('versions', lazy='dynamic',
                             cascade='all, delete-orphan'))
    __table_args__ = (db.UniqueConstraint('script_id', 'version_number', name='uq_pytest_script_version'),)
    def to_dict(self):
        return {
            'id': self.id, 'version_id': self.version_id, 'script_id': self.script_id,
            'version_number': self.version_number, 'content': self.content,
            'script_path': self.script_path, 'file_size': self.file_size,
            'change_log': self.change_log, 'model_used': self.model_used,
            'generation_time': self.generation_time, 'created_by': self.created_by,
            'created_at': self.created_at.isoformat() if self.created_at else None,
        }


# ============================================================
# 5. Prompt 模板表 (prompt_templates)
# ============================================================
class PromptTemplate(db.Model):
    __tablename__ = 'prompt_templates'

    id = db.Column(db.BigInteger, primary_key=True, autoincrement=True)
    name = db.Column(db.String(100), nullable=False, comment='模板名称')
    category = db.Column(db.String(50), nullable=False, comment='分类: jmeter_single/jmeter_multi/pytest/analyze/security/custom')
    content = db.Column(db.Text, nullable=False, comment='Prompt 模板内容')
    description = db.Column(db.String(255), comment='模板描述')
    is_default = db.Column(db.Boolean, default=False, comment='是否内置默认模板')
    is_active = db.Column(db.Boolean, default=True, comment='是否启用')
    created_by = db.Column(db.BigInteger, comment='创建用户 ID')
    fixes = db.Column(db.Text, comment='AI 自动优化建议(JSON 数组)')
    created_at = db.Column(db.TIMESTAMP, default=db.func.current_timestamp())
    updated_at = db.Column(db.TIMESTAMP, default=db.func.current_timestamp(), onupdate=db.func.current_timestamp())

    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'category': self.category,
            'content': self.content,
            'description': self.description,
            'is_default': self.is_default,
            'is_active': self.is_active,
            'created_by': self.created_by,
            'fixes': self.fixes,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }


# ============================================================
# 6. 操作日志表 (operation_logs)
# ============================================================
class OperationLog(db.Model):
    __tablename__ = 'operation_logs'

    id = db.Column(db.BigInteger, primary_key=True, autoincrement=True)
    log_id = db.Column(db.String(64), nullable=False, unique=True, comment='日志唯一标识')
    operation_type = db.Column(db.String(50), nullable=False, comment='操作类型')
    operation_desc = db.Column(db.String(255), comment='操作描述')
    target_type = db.Column(db.String(50), comment='对象类型')
    target_id = db.Column(db.String(64), comment='对象 ID')
    status = db.Column(db.String(20), default='success', comment='状态')
    error_message = db.Column(db.Text, comment='错误信息')
    request_ip = db.Column(db.String(50), comment='IP')
    request_method = db.Column(db.String(10), comment='HTTP 方法')
    request_path = db.Column(db.String(255), comment='路径')
    request_params = db.Column(db.Text, comment='参数 JSON')
    response_data = db.Column(db.Text, comment='响应 JSON')
    execution_time = db.Column(db.Integer, default=0, comment='耗时 ms')
    user_id = db.Column(db.BigInteger, comment='用户 ID')
    username = db.Column(db.String(50), comment='用户名')
    created_at = db.Column(db.TIMESTAMP, default=db.func.current_timestamp())

    def to_dict(self):
        return {
            'id': self.id,
            'log_id': self.log_id,
            'operation_type': self.operation_type,
            'status': self.status,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }

# ============================================================
# 7. 脚本生成历史表 (script_generation_history)
# ============================================================
class ScriptGenerationHistory(db.Model):
    __tablename__ = 'script_generation_history'

    id = db.Column(db.BigInteger, primary_key=True, autoincrement=True)
    script_id = db.Column(db.String(64), nullable=False, comment='脚本唯一标识')
    name = db.Column(db.String(255), nullable=False, comment='脚本名称')
    requirement = db.Column(db.String(255), comment='生成需求摘要')
    model_used = db.Column(db.String(100), default='deepseek-v4-pro', comment='AI 模型')
    file_size = db.Column(db.BigInteger, default=0, comment='文件大小')
    generation_time = db.Column(db.Integer, default=0, comment='生成耗时 ms')
    status = db.Column(db.String(20), default='success', comment='状态')
    error_message = db.Column(db.Text, comment='错误信息')
    created_at = db.Column(db.TIMESTAMP, default=db.func.current_timestamp())

    def to_dict(self):
        return {
            'id': self.id,
            'script_id': self.script_id,
            'name': self.name,
            'requirement': self.requirement,
            'model_used': self.model_used,
            'file_size': self.file_size,
            'generation_time': self.generation_time,
            'status': self.status,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }


# ============================================================
# 8. 角色表 (roles)
# ============================================================
class Role(db.Model):
    __tablename__ = 'roles'

    id = db.Column(db.BigInteger, primary_key=True, autoincrement=True)
    role_code = db.Column(db.String(30), nullable=False, unique=True, comment='角色代码')
    role_name = db.Column(db.String(50), nullable=False, comment='角色中文名称')
    description = db.Column(db.String(255), comment='角色描述')
    is_active = db.Column(db.Boolean, default=True, comment='是否启用')
    created_at = db.Column(db.TIMESTAMP, default=db.func.current_timestamp())
    updated_at = db.Column(db.TIMESTAMP, default=db.func.current_timestamp(), onupdate=db.func.current_timestamp())

    def to_dict(self):
        return {
            'id': self.id,
            'role_code': self.role_code,
            'role_name': self.role_name,
            'description': self.description,
            'is_active': self.is_active
        }

# ============================================================
# 9. 权限表 (permissions)
# ============================================================
class Permission(db.Model):
    __tablename__ = 'permissions'

    id = db.Column(db.BigInteger, primary_key=True, autoincrement=True)
    permission_code = db.Column(db.String(50), nullable=False, unique=True, comment='权限代码')
    permission_name = db.Column(db.String(100), nullable=False, comment='权限名称')
    menu_path = db.Column(db.String(100), comment='对应的侧边栏路径')
    description = db.Column(db.String(255), comment='描述')
    created_at = db.Column(db.TIMESTAMP, default=db.func.current_timestamp())

    def to_dict(self):
        return {
            'id': self.id,
            'permission_code': self.permission_code,
            'permission_name': self.permission_name,
            'menu_path': self.menu_path,
            'description': self.description
        }

# ============================================================
# 10. 角色权限关联表 (role_permissions)
# ============================================================
class RolePermission(db.Model):
    __tablename__ = 'role_permissions'

    id = db.Column(db.BigInteger, primary_key=True, autoincrement=True)
    role_id = db.Column(db.BigInteger, db.ForeignKey('roles.id', ondelete='CASCADE'), nullable=False, comment='角色ID')
    permission_id = db.Column(db.BigInteger, db.ForeignKey('permissions.id', ondelete='CASCADE'), nullable=False, comment='权限ID')
    created_at = db.Column(db.TIMESTAMP, default=db.func.current_timestamp())

# ============================================================
# 11. 用户操作日志表 (user_logs)
# ============================================================
class UserLog(db.Model):
    __tablename__ = 'user_logs'

    id = db.Column(db.BigInteger, primary_key=True, autoincrement=True)
    user_id = db.Column(db.BigInteger, comment='操作用户ID')
    username = db.Column(db.String(50), comment='操作用户名')
    action = db.Column(db.String(50), nullable=False, comment='操作类型')
    target_type = db.Column(db.String(30), comment='目标对象类型')
    target_id = db.Column(db.BigInteger, comment='目标对象ID')
    detail = db.Column(db.Text, comment='操作详情')
    ip_address = db.Column(db.String(50), comment='操作IP')
    status = db.Column(db.String(20), default='success', comment='success/failed')
    created_at = db.Column(db.TIMESTAMP, default=db.func.current_timestamp())

    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'username': self.username,
            'action': self.action,
            'target_type': self.target_type,
            'target_id': self.target_id,
            'detail': self.detail,
            'ip_address': self.ip_address,
            'status': self.status,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }


# ============================================================
# 12. 对话表 (conversations)
# ============================================================
class Conversation(db.Model):
    __tablename__ = 'conversations'

    id = db.Column(db.BigInteger, primary_key=True, autoincrement=True)
    conversation_id = db.Column(db.String(64), nullable=False, unique=True, comment='对话唯一标识')
    title = db.Column(db.String(255), comment='对话标题')
    service_type = db.Column(db.String(30), default='playwright', comment='服务类型: jmeter/playwright/pytest')
    created_by = db.Column(db.BigInteger, comment='创建用户 ID')
    created_at = db.Column(db.TIMESTAMP, default=db.func.current_timestamp())
    updated_at = db.Column(db.TIMESTAMP, default=db.func.current_timestamp(), onupdate=db.func.current_timestamp())

    messages = db.relationship('ConversationMessage', backref='conversation', lazy='dynamic', cascade='all, delete-orphan')

    def to_dict(self):
        return {
            'id': self.id,
            'conversation_id': self.conversation_id,
            'title': self.title,
            'service_type': self.service_type,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'message_count': self.messages.count(),
        }

# ============================================================
# 13. 对话消息表 (conversation_messages)
# ============================================================
class ConversationMessage(db.Model):
    __tablename__ = 'conversation_messages'

    id = db.Column(db.BigInteger, primary_key=True, autoincrement=True)
    conversation_id = db.Column(db.String(64), db.ForeignKey('conversations.conversation_id', ondelete='CASCADE'), nullable=False, comment='对话 ID')
    role = db.Column(db.String(20), nullable=False, comment='角色: user/assistant/system')
    content = db.Column(db.Text, nullable=False, comment='消息内容')
    model_used = db.Column(db.String(100), comment='使用的 AI 模型')
    tokens_used = db.Column(db.Integer, default=0, comment='消耗 token 数')
    created_at = db.Column(db.TIMESTAMP, default=db.func.current_timestamp())

    def to_dict(self):
        return {
            'id': self.id,
            'conversation_id': self.conversation_id,
            'role': self.role,
            'content': self.content,
            'model_used': self.model_used,
            'created_at': self.created_at.isoformat() if self.created_at else None,
        }


# ============================================================
# 14. BatchJob 批量任务
# ============================================================
class BatchJob(db.Model):
    """批量任务（DB 持久化，重启不丢）"""
    __tablename__ = "batch_jobs"

    STATUS_CHOICES = (
        ('pending', 'Pending'),
        ('running', 'Running'),
        ('completed', 'Completed'),
        ('stopped', 'Stopped'),
        ('failed', 'Failed'),
    )

    id = db.Column(db.String(64), primary_key=True, comment="batch_id")
    name = db.Column(db.String(255), comment="批量任务名称")
    status = db.Column(db.String(20), default="pending", comment=f"状态: {dict(STATUS_CHOICES)}")
    total = db.Column(db.Integer, default=0)
    current = db.Column(db.Integer, default=0)
    results_json = db.Column(db.Text, comment="JSON results")
    scripts_json = db.Column(db.Text, comment="JSON script_ids")
    last_heartbeat = db.Column(db.TIMESTAMP, default=db.func.current_timestamp(), onupdate=db.func.current_timestamp())
    created_at = db.Column(db.TIMESTAMP, default=db.func.current_timestamp())
    created_by = db.Column(db.BigInteger, comment="创建用户 ID")

    # ── 状态转换方法 ──

    def start(self):
        """pending → running"""
        if self.status not in ('pending', 'running'):
            raise InvalidStateTransitionError(
                f"BatchJob cannot transition from '{self.status}' to 'running'"
            )
        if self.status == 'running':
            return  # idempotent: already running (e.g. after restart)
        self.status = 'running'

    def complete(self):
        """running → completed"""
        if self.status != 'running':
            raise InvalidStateTransitionError(
                f"BatchJob cannot transition from '{self.status}' to 'completed'"
            )
        self.status = 'completed'

    def cancel(self):
        """running → stopped"""
        if self.status != 'running':
            raise InvalidStateTransitionError(
                f"BatchJob cannot transition from '{self.status}' to 'stopped'"
            )
        self.status = 'stopped'

    def fail(self):
        """running → failed"""
        if self.status != 'running':
            raise InvalidStateTransitionError(
                f"BatchJob cannot transition from '{self.status}' to 'failed'"
            )
        self.status = 'failed'


# ============================================================
# 15. AI 响应日志表 (ai_response_logs)
# ============================================================
class AiResponseLog(db.Model):
    __tablename__ = 'ai_response_logs'

    id = db.Column(db.BigInteger, primary_key=True, autoincrement=True)
    platform = db.Column(db.String(32), nullable=False, comment='jmeter|playwright|batch|pytest|nmap')
    req_type = db.Column(db.String(32), nullable=False, comment='generate|execute|batch_generate')
    req_id = db.Column(db.String(64), nullable=False, comment='script_id or batch_id or task_id')
    req_prompt = db.Column(db.Text, nullable=True)
    resp_content = db.Column(db.LargeBinary, nullable=True)
    model = db.Column(db.String(64), nullable=True)
    duration_ms = db.Column(db.Integer, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.now)
    created_by = db.Column(db.String(50), nullable=True, comment='创建用户名称')
    template_name = db.Column(db.String(100), nullable=True, comment='使用的模板名称')
    script_name = db.Column(db.String(255), nullable=True, comment='生成的脚本名称')
    status = db.Column(db.String(20), nullable=True, comment='状态: success/failed')
    error_message = db.Column(db.Text, nullable=True, comment='失败原因')


# ============================================================
# 16. SonarQube 集成任务表 (sonarqube_tasks)
# ============================================================
class SonarQubeTask(db.Model):
    __tablename__ = 'sonarqube_tasks'

    task_id = db.Column(db.String(128), primary_key=True, comment='任务唯一标识')
    project_key = db.Column(db.String(255), nullable=False, comment='SonarQube 项目 Key')
    repo_path = db.Column(db.String(500), comment='代码仓库路径')
    changed_files = db.Column(db.Text, comment='变更文件列表 JSON')
    issues_json = db.Column(db.Text, comment='SonarQube issues JSON')
    coverage_gap_json = db.Column(db.Text, comment='覆盖率缺口 JSON')
    commit_hash = db.Column(db.String(64), comment='Git commit hash')
    branch = db.Column(db.String(100), default='main', comment='分支名')
    status = db.Column(db.String(20), default='received', comment='received/processing/completed/failed')
    results_json = db.Column(db.Text, comment='生成结果 JSON')
    error_message = db.Column(db.Text, comment='错误信息')
    created_by = db.Column(db.BigInteger, comment='创建用户 ID')
    created_at = db.Column(db.TIMESTAMP, default=db.func.current_timestamp())
    processed_at = db.Column(db.DateTime, comment='处理完成时间')


# ============================================================
# 数据库初始化函数
# ============================================================
def init_db(app):
    """初始化数据库连接"""
    db.init_app(app)

    with app.app_context():
        try:
            db.create_all()
            print("[INFO] Database tables ensured!")
        except Exception as e:
            print(f"[WARN] Could not ensure tables: {e}")

        try:
            # 测试连接
            with db.engine.connect() as conn:
                conn.execute(text('SELECT 1'))
                conn.commit()
            print("[INFO] Database connection successful!")
        except Exception as e:
            print(f"[ERROR] Database connection failed: {e}")
            raise
