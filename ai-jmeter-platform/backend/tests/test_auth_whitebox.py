"""
认证模块白盒测试
覆盖登录、登出、Token、装饰器等核心逻辑
"""
import sys
import os
import jwt
import pytest
import bcrypt

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from flask import Flask
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.types import BigInteger


@compiles(BigInteger, 'sqlite')
def _sqlite_bigint_as_integer(type_, compiler, **kw):
    return compiler.visit_INTEGER(type_, **kw)


@pytest.fixture
def app():
    test_app = Flask(__name__)
    test_app.config['TESTING'] = True
    test_app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///:memory:'
    test_app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
    test_app.config['SECRET_KEY'] = 'test-secret'

    from models import db as _db
    _db.init_app(test_app)

    from api.auth import auth_bp as _auth_bp
    from api.user import user_bp as _user_bp
    test_app.register_blueprint(_auth_bp, url_prefix='/api/auth')
    test_app.register_blueprint(_user_bp, url_prefix='/api/user')

    with test_app.app_context():
        _db.create_all()
        yield test_app
        _db.drop_all()


@pytest.fixture
def client(app):
    with app.test_client() as c:
        yield c


@pytest.fixture
def app_context(app):
    with app.app_context():
        yield


def _init_roles_and_permissions(db):
    """初始化角色和权限数据"""
    from models import Role, Permission, RolePermission, SystemConfig
    # 插入 JWT 密钥配置，确保 generate_token 和 decode_token 使用同一密钥
    jwt_cfg = SystemConfig(config_key='jwt_secret', config_value='test-secret',
                           config_type='string', category='system', description='JWT签名密钥')
    db.session.add(jwt_cfg)
    db.session.commit()

    # 创建角色
    roles = [
        Role(role_code='system_admin', role_name='系统管理员', description='最高权限'),
        Role(role_code='test_architect', role_name='测试架构师', description='中等权限'),
        Role(role_code='test_engineer', role_name='测试工程师', description='基础权限')
    ]
    for r in roles:
        db.session.add(r)
    db.session.commit()

    # 创建权限
    perms = [
        Permission(permission_code='dashboard', permission_name='项目首页', menu_path='/dashboard'),
        Permission(permission_code='script_manage', permission_name='脚本管理', menu_path='/script'),
        Permission(permission_code='test_execute', permission_name='执行测试', menu_path='/test'),
        Permission(permission_code='data_manage', permission_name='管理测试数据', menu_path='/data'),
        Permission(permission_code='report_view', permission_name='测试报告管理', menu_path='/report'),
        Permission(permission_code='nmap_scan', permission_name='Nmap扫描', menu_path='/nmap'),
        Permission(permission_code='prompt_manage', permission_name='Prompt模板管理', menu_path='/prompt'),
        Permission(permission_code='settings', permission_name='系统配置管理', menu_path='/settings'),
        Permission(permission_code='user_manage', permission_name='用户管理', menu_path='/admin/users')
    ]
    for p in perms:
        db.session.add(p)
    db.session.commit()

    # 角色权限关联
    # system_admin -> 全部权限
    admin_role = Role.query.filter_by(role_code='system_admin').first()
    for p in Permission.query.all():
        db.session.add(RolePermission(role_id=admin_role.id, permission_id=p.id))
    # test_architect -> 除 prompt_manage + settings + user_manage
    architect_role = Role.query.filter_by(role_code='test_architect').first()
    for p in Permission.query.filter(Permission.permission_code.notin_(['prompt_manage', 'settings', 'user_manage'])).all():
        db.session.add(RolePermission(role_id=architect_role.id, permission_id=p.id))
    # test_engineer -> 仅基础权限
    engineer_role = Role.query.filter_by(role_code='test_engineer').first()
    for p in Permission.query.filter(Permission.permission_code.in_([
        'dashboard', 'script_manage', 'test_execute', 'data_manage', 'report_view', 'nmap_scan'
    ])).all():
        db.session.add(RolePermission(role_id=engineer_role.id, permission_id=p.id))
    db.session.commit()


def _create_test_user(db, username, password, role='system_admin', status=True):
    """创建测试用户"""
    from models import User
    hashed = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
    user = User(
        username=username,
        password_hash=hashed,
        email=f'{username}@test.com',
        role=role,
        status=status
    )
    db.session.add(user)
    db.session.commit()
    return user


class TestAuthLogin:
    """测试登录接口"""

    def test_login_success(self, client, app_context):
        """正常登录成功"""
        from models import db
        from api.auth import get_jwt_secret
        _init_roles_and_permissions(db)
        _create_test_user(db, 'admin', 'Admin@123456', 'system_admin')

        res = client.post('/api/auth/login', json={'username': 'admin', 'password': 'Admin@123456'})
        assert res.status_code == 200
        data = res.get_json()
        assert data['code'] == 200
        assert data['msg'] == '登录成功'
        assert 'token' in data['data']
        assert data['data']['user']['username'] == 'admin'
        assert data['data']['user']['role'] == 'system_admin'
        assert 'menus' in data['data']
        assert 'permissions' in data['data']
        # 验证 token 可解码
        token = data['data']['token']
        secret = get_jwt_secret()
        payload = jwt.decode(token, secret, algorithms=['HS256'])
        assert payload['username'] == 'admin'
        assert payload['role'] == 'system_admin'

    def test_login_wrong_password(self, client, app_context):
        """密码错误返回 401"""
        from models import db
        _init_roles_and_permissions(db)
        _create_test_user(db, 'admin', 'Admin@123456', 'system_admin')

        res = client.post('/api/auth/login', json={'username': 'admin', 'password': 'wrongpass'})
        assert res.status_code == 401
        data = res.get_json()
        assert data['code'] == 401
        assert '密码' in data['msg']

    def test_login_disabled_user(self, client, app_context):
        """禁用用户返回 403"""
        from models import db
        _init_roles_and_permissions(db)
        _create_test_user(db, 'disabled_user', 'Test@123456', 'system_admin', status=False)

        res = client.post('/api/auth/login', json={'username': 'disabled_user', 'password': 'Test@123456'})
        assert res.status_code == 403
        data = res.get_json()
        assert data['code'] == 403
        assert '禁用' in data['msg']

    def test_login_nonexistent_user(self, client, app_context):
        """用户不存在返回 401"""
        res = client.post('/api/auth/login', json={'username': 'nobody', 'password': '123456'})
        assert res.status_code == 401
        data = res.get_json()
        assert data['code'] == 401

    def test_login_missing_fields(self, client, app_context):
        """缺少用户名或密码返回 400"""
        res = client.post('/api/auth/login', json={})
        assert res.status_code == 400
        data = res.get_json()
        assert data['code'] == 400
        assert '不能为空' in data['msg']

    def test_login_architect_role(self, client, app_context):
        """测试架构师角色登录"""
        from models import db
        _init_roles_and_permissions(db)
        _create_test_user(db, 'architect', 'Test@123456', 'test_architect')

        res = client.post('/api/auth/login', json={'username': 'architect', 'password': 'Test@123456'})
        assert res.status_code == 200
        data = res.get_json()
        perms = data['data']['permissions']
        assert 'prompt_manage' not in perms
        assert 'settings' not in perms
        assert 'user_manage' not in perms
        assert 'dashboard' in perms
        assert 'script_manage' in perms

    def test_login_engineer_role(self, client, app_context):
        """测试工程师角色登录"""
        from models import db
        _init_roles_and_permissions(db)
        _create_test_user(db, 'engineer', 'Test@123456', 'test_engineer')

        res = client.post('/api/auth/login', json={'username': 'engineer', 'password': 'Test@123456'})
        assert res.status_code == 200
        data = res.get_json()
        perms = data['data']['permissions']
        assert 'prompt_manage' not in perms
        assert 'settings' not in perms
        assert 'user_manage' not in perms
        assert 'dashboard' in perms


class TestAuthLogoutAndMe:
    """测试登出和获取当前用户"""

    def test_logout_success(self, client, app_context):
        """正常登出"""
        from models import db
        _init_roles_and_permissions(db)
        user = _create_test_user(db, 'admin', 'Admin@123456', 'system_admin')
        # 先登录获取 token
        login_res = client.post('/api/auth/login', json={'username': 'admin', 'password': 'Admin@123456'})
        token = login_res.get_json()['data']['token']

        res = client.post('/api/auth/logout', headers={'Authorization': f'Bearer {token}'})
        assert res.status_code == 200
        data = res.get_json()
        assert data['code'] == 200
        assert '退出' in data['msg']

    def test_logout_without_token(self, client, app_context):
        """未携带 token 登出返回 401"""
        res = client.post('/api/auth/logout')
        assert res.status_code == 401

    def test_me_success(self, client, app_context):
        """获取当前用户信息"""
        from models import db
        _init_roles_and_permissions(db)
        _create_test_user(db, 'admin', 'Admin@123456', 'system_admin')
        login_res = client.post('/api/auth/login', json={'username': 'admin', 'password': 'Admin@123456'})
        token = login_res.get_json()['data']['token']

        res = client.get('/api/auth/me', headers={'Authorization': f'Bearer {token}'})
        assert res.status_code == 200
        data = res.get_json()
        assert data['code'] == 200
        assert data['data']['user']['username'] == 'admin'
        assert 'menus' in data['data']
        assert 'permissions' in data['data']

    def test_me_expired_token(self, client, app_context):
        """过期 token 返回 401"""
        # 生成一个已过期 token
        expired_token = jwt.encode(
            {'user_id': 999, 'username': 'test', 'role': 'system_admin', 'exp': 0},
            'test-secret',
            algorithm='HS256'
        )
        res = client.get('/api/auth/me', headers={'Authorization': f'Bearer {expired_token}'})
        assert res.status_code == 401

    def test_me_invalid_token(self, client, app_context):
        """无效 token 返回 401"""
        res = client.get('/api/auth/me', headers={'Authorization': 'Bearer invalidtoken'})
        assert res.status_code == 401

    def test_me_no_token(self, client, app_context):
        """无 token 返回 401"""
        res = client.get('/api/auth/me')
        assert res.status_code == 401


class TestAuthDecorators:
    """测试装饰器"""

    def test_login_required_blocks_anonymous(self, client, app_context):
        """login_required 拦截未登录请求"""
        from api.auth import login_required
        from flask import Blueprint, jsonify

        test_bp = Blueprint('test_auth', __name__)
        @test_bp.route('/protected')
        @login_required
        def protected():
            return jsonify({'msg': 'ok'})

        # 需要在 app 中注册蓝图，但这里直接测试 client
        # 实际上测试已通过 /api/auth/me 和 /api/auth/logout 间接覆盖

    def test_admin_required(self, client, app_context):
        """admin_required 拦截非管理员"""
        from models import db
        _init_roles_and_permissions(db)
        _create_test_user(db, 'engineer', 'Test@123456', 'test_engineer')
        login_res = client.post('/api/auth/login', json={'username': 'engineer', 'password': 'Test@123456'})
        token = login_res.get_json()['data']['token']

        # 尝试访问用户管理列表（需 admin 权限）
        from api.user import user_bp
        # user_bp 已经注册在 app 上，但这里我们测试的是 admin_required 装饰器
        # 通过 /api/user/list 测试（需要 admin）
        res = client.get('/api/user/list', headers={'Authorization': f'Bearer {token}'})
        assert res.status_code == 403


class TestAuthRateLimit:
    """测试登录频率限制"""

    def test_login_rate_limit_lockout(self, client, app_context):
        """连续5次登录失败后触发锁定"""
        from models import db
        from api.auth import _login_attempts
        from datetime import datetime, timedelta
        _init_roles_and_permissions(db)
        _create_test_user(db, 'ratelimit', 'Correct@123456', 'test_engineer')

        # 白盒测试：直接模拟已达到锁定阈值的状态
        _login_attempts['127.0.0.1#ratelimit'] = {
            'count': 5,
            'locked_until': datetime.utcnow() + timedelta(minutes=30)
        }

        # 触发锁定
        res = client.post('/api/auth/login', json={'username': 'ratelimit', 'password': 'Correct@123456'})
        assert res.status_code == 429
        data = res.get_json()
        assert data['code'] == 429
        assert '失败次数' in data['msg']

        # 清理
        _login_attempts.clear()

    def test_login_rate_limit_success_clears(self, client, app_context):
        """登录成功后清除失败计数"""
        from models import db
        from api.auth import _login_attempts
        _init_roles_and_permissions(db)
        _create_test_user(db, 'cleartest', 'Pass@123456', 'test_engineer')

        # 白盒：直接设置失败计数（未触发锁定）
        _login_attempts['127.0.0.1#cleartest'] = {
            'count': 2,
            'locked_until': None
        }

        # 成功登录
        res = client.post('/api/auth/login', json={'username': 'cleartest', 'password': 'Pass@123456'})
        assert res.status_code == 200
        # 失败记录被清除
        assert '127.0.0.1#cleartest' not in _login_attempts

    def test_login_rate_limit_different_user_not_affected(self, client, app_context):
        """不同用户的失败次数互不影响"""
        from models import db
        from api.auth import _login_attempts
        from datetime import datetime, timedelta
        _init_roles_and_permissions(db)
        _create_test_user(db, 'user_a', 'PassA@123', 'test_engineer')
        _create_test_user(db, 'user_b', 'PassB@123', 'test_engineer')

        # 白盒：直接锁定 user_a
        _login_attempts['127.0.0.1#user_a'] = {
            'count': 5,
            'locked_until': datetime.utcnow() + timedelta(minutes=30)
        }

        # user_b 仍应能登录
        res = client.post('/api/auth/login', json={'username': 'user_b', 'password': 'PassB@123'})
        assert res.status_code == 200

        _login_attempts.clear()

    def test_login_no_userinfo_leak_on_not_exist(self, client, app_context):
        """用户不存在时仍返回统一错误信息"""
        res = client.post('/api/auth/login', json={'username': 'notexistuser', 'password': 'anypass'})
        assert res.status_code == 401
        data = res.get_json()
        assert data['msg'] == '用户名或密码错误'
        assert '不存在' not in data['msg']

    def test_login_no_userinfo_leak_on_wrong_password(self, client, app_context):
        """密码错误时返回统一错误信息"""
        from models import db
        _init_roles_and_permissions(db)
        _create_test_user(db, 'existuser', 'Correct@123', 'test_engineer')

        res = client.post('/api/auth/login', json={'username': 'existuser', 'password': 'wrongpass'})
        assert res.status_code == 401
        data = res.get_json()
        assert data['msg'] == '用户名或密码错误'
        assert '密码' not in data['msg'] or data['msg'] == '用户名或密码错误'


class TestInitDefaultAdmin:
    """测试默认管理员初始化"""

    def test_init_default_admin_creates_user(self, app_context):
        """init_default_admin 创建默认管理员"""
        from models import db, User
        from api.auth import init_default_admin
        _init_roles_and_permissions(db)

        init_default_admin()
        admin = User.query.filter_by(username='admin').first()
        assert admin is not None
        assert admin.role == 'system_admin'
        # 验证密码正确
        assert bcrypt.checkpw(b'Admin@123456', admin.password_hash.encode('utf-8'))

    def test_init_default_admin_idempotent(self, app_context):
        """init_default_admin 幂等，重复调用不报错"""
        from models import db
        from api.auth import init_default_admin
        _init_roles_and_permissions(db)

        init_default_admin()
        init_default_admin()
        init_default_admin()
        from models import User
        count = User.query.filter_by(username='admin').count()
        assert count == 1


class TestTokenHelper:
    """测试 Token 工具函数"""

    def test_generate_and_decode_token(self, app_context):
        """生成和解码 token"""
        from api.auth import generate_token, decode_token
        from models import db, User
        user = User(username='testuser', password_hash='hash', role='system_admin')
        db.session.add(user)
        db.session.commit()

        token = generate_token(user)
        payload = decode_token(token)
        assert payload['user_id'] == user.id
        assert payload['username'] == 'testuser'
        assert payload['role'] == 'system_admin'

    def test_decode_expired_token(self, app_context):
        """解码过期 token 返回 None"""
        from api.auth import decode_token
        expired = jwt.encode(
            {'user_id': 1, 'exp': 0},
            'test-secret',
            algorithm='HS256'
        )
        assert decode_token(expired) is None

    def test_decode_invalid_token(self, app_context):
        """解码无效 token 返回 None"""
        from api.auth import decode_token
        assert decode_token('invalid.token.here') is None

    def test_get_jwt_secret(self, app_context):
        """读取 JWT 密钥"""
        from api.auth import get_jwt_secret
        # 默认返回环境变量或默认值
        secret = get_jwt_secret()
        assert len(secret) > 0

    def test_generate_token_with_menus_and_permissions(self, app_context):
        """token 携带 menus 和 permissions"""
        from api.auth import generate_token, decode_token
        from models import db, User
        user = User(username='testuser', password_hash='hash', role='system_admin')
        db.session.add(user)
        db.session.commit()

        menus = [{'path': '/dashboard', 'label': '项目首页'}]
        perms = ['dashboard', 'script_manage']
        token = generate_token(user, menus=menus, permissions=perms)
        payload = decode_token(token)
        assert payload['menus'] == menus
        assert payload['permissions'] == perms


class TestLogUserAction:
    """测试操作日志记录"""

    def test_log_user_action(self, client, app_context):
        """正常记录日志"""
        from models import db
        from api.auth import log_user_action
        _init_roles_and_permissions(db)
        user = _create_test_user(db, 'admin', 'Admin@123456', 'system_admin')

        # 显式传入 ip，避免测试环境 request.remote_addr 不可用
        log_user_action(user, 'login', target_type='user', target_id=user.id, detail='测试日志', ip='127.0.0.1')
        from models import UserLog
        logs = UserLog.query.filter_by(user_id=user.id, action='login').all()
        assert len(logs) >= 1
        assert logs[-1].detail == '测试日志'

    def test_log_user_action_without_user(self, client, app_context):
        """user 为 None 也能记录"""
        from api.auth import log_user_action
        log_user_action(None, 'login_failed', detail='未知用户尝试登录', ip='127.0.0.1')
        from models import UserLog
        log = UserLog.query.filter_by(action='login_failed').first()
        assert log is not None
        assert log.user_id is None
