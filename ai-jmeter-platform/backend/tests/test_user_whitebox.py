"""
用户管理模块白盒测试
覆盖用户 CRUD、角色变更、密码重置、状态切换、权限检查
"""
import sys
import os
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
    from conftest import _patch_test_app_auth

    from api.user import user_bp as _user_bp
    test_app.register_blueprint(_auth_bp, url_prefix='/api/auth')
    test_app.register_blueprint(_user_bp, url_prefix='/api/user')

    _patch_test_app_auth(test_app)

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
    """初始化角色和权限"""
    from models import Role, Permission, RolePermission
    roles = [
        Role(role_code='system_admin', role_name='系统管理员', description='最高权限'),
        Role(role_code='test_architect', role_name='测试架构师', description='中等权限'),
        Role(role_code='test_engineer', role_name='测试工程师', description='基础权限')
    ]
    for r in roles:
        db.session.add(r)
    db.session.commit()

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

    # 关联权限
    admin_role = Role.query.filter_by(role_code='system_admin').first()
    for p in Permission.query.all():
        db.session.add(RolePermission(role_id=admin_role.id, permission_id=p.id))
    architect_role = Role.query.filter_by(role_code='test_architect').first()
    for p in Permission.query.filter(Permission.permission_code.notin_(['prompt_manage', 'settings', 'user_manage'])).all():
        db.session.add(RolePermission(role_id=architect_role.id, permission_id=p.id))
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


def _get_admin_token(client):
    """获取管理员 token"""
    res = client.post('/api/auth/login', json={'username': 'admin', 'password': 'Admin@123456'})
    return res.get_json()['data']['token']


class TestUserList:
    """测试用户列表查询"""

    def test_list_users_success(self, client, app_context):
        """管理员查询用户列表"""
        from models import db
        _init_roles_and_permissions(db)
        _create_test_user(db, 'admin', 'Admin@123456', 'system_admin')
        _create_test_user(db, 'user1', 'Test@123456', 'test_engineer')
        _create_test_user(db, 'user2', 'Test@123456', 'test_architect')
        token = _get_admin_token(client)

        res = client.get('/api/user/list', headers={'Authorization': f'Bearer {token}'})
        assert res.status_code == 200
        data = res.get_json()
        assert data['code'] == 200
        assert data['data']['total'] >= 3
        assert len(data['data']['list']) >= 3

    def test_list_users_with_keyword(self, client, app_context):
        """关键字搜索"""
        from models import db
        _init_roles_and_permissions(db)
        _create_test_user(db, 'admin', 'Admin@123456', 'system_admin')
        _create_test_user(db, 'alice', 'Test@123456', 'test_engineer')
        token = _get_admin_token(client)

        res = client.get('/api/user/list?keyword=alice', headers={'Authorization': f'Bearer {token}'})
        assert res.status_code == 200
        data = res.get_json()
        names = [u['username'] for u in data['data']['list']]
        assert 'alice' in names

    def test_list_users_with_role_filter(self, client, app_context):
        """按角色筛选"""
        from models import db
        _init_roles_and_permissions(db)
        _create_test_user(db, 'admin', 'Admin@123456', 'system_admin')
        _create_test_user(db, 'eng', 'Test@123456', 'test_engineer')
        token = _get_admin_token(client)

        res = client.get('/api/user/list?role=test_engineer', headers={'Authorization': f'Bearer {token}'})
        assert res.status_code == 200
        data = res.get_json()
        for u in data['data']['list']:
            assert u['role'] == 'test_engineer'

    def test_list_users_pagination(self, client, app_context):
        """分页查询"""
        from models import db
        _init_roles_and_permissions(db)
        _create_test_user(db, 'admin', 'Admin@123456', 'system_admin')
        for i in range(5):
            _create_test_user(db, f'user{i}', 'Test@123456', 'test_engineer')
        token = _get_admin_token(client)

        res = client.get('/api/user/list?page=1&page_size=2', headers={'Authorization': f'Bearer {token}'})
        assert res.status_code == 200
        data = res.get_json()
        assert data['data']['page'] == 1
        assert data['data']['page_size'] == 2
        assert len(data['data']['list']) <= 2

    def test_list_users_non_admin(self, client, app_context):
        """非管理员访问返回 403"""
        from models import db
        _init_roles_and_permissions(db)
        _create_test_user(db, 'admin', 'Admin@123456', 'system_admin')
        _create_test_user(db, 'engineer', 'Test@123456', 'test_engineer')
        login_res = client.post('/api/auth/login', json={'username': 'engineer', 'password': 'Test@123456'})
        token = login_res.get_json()['data']['token']

        res = client.get('/api/user/list', headers={'Authorization': f'Bearer {token}'})
        assert res.status_code == 403

    def test_list_users_without_token(self, client, app_context):
        """未登录访问返回 401"""
        res = client.get('/api/user/list')
        assert res.status_code == 401


class TestUserGet:
    """测试获取单个用户"""

    def test_get_user_success(self, client, app_context):
        """获取用户详情"""
        from models import db
        _init_roles_and_permissions(db)
        admin = _create_test_user(db, 'admin', 'Admin@123456', 'system_admin')
        token = _get_admin_token(client)

        res = client.get(f'/api/user/{admin.id}', headers={'Authorization': f'Bearer {token}'})
        assert res.status_code == 200
        data = res.get_json()
        assert data['code'] == 200
        assert data['data']['username'] == 'admin'

    def test_get_user_not_found(self, client, app_context):
        """用户不存在返回 404"""
        from models import db
        _init_roles_and_permissions(db)
        _create_test_user(db, 'admin', 'Admin@123456', 'system_admin')
        token = _get_admin_token(client)

        res = client.get('/api/user/99999', headers={'Authorization': f'Bearer {token}'})
        assert res.status_code == 404


class TestUserCreate:
    """测试创建用户"""

    def test_create_user_success(self, client, app_context):
        """创建用户成功"""
        from models import db
        _init_roles_and_permissions(db)
        _create_test_user(db, 'admin', 'Admin@123456', 'system_admin')
        token = _get_admin_token(client)

        res = client.post('/api/user', headers={'Authorization': f'Bearer {token}'}, json={
            'username': 'newuser',
            'password': 'NewPass@123',
            'email': 'newuser@test.com',
            'phone': '13800138000',
            'department': '测试部',
            'role': 'test_engineer',
            'description': '新员工'
        })
        assert res.status_code == 200
        data = res.get_json()
        assert data['code'] == 200
        assert '创建成功' in data['msg']

        # 验证用户可登录
        login_res = client.post('/api/auth/login', json={'username': 'newuser', 'password': 'NewPass@123'})
        assert login_res.status_code == 200

    def test_create_user_duplicate_username(self, client, app_context):
        """用户名重复返回 400"""
        from models import db
        _init_roles_and_permissions(db)
        _create_test_user(db, 'admin', 'Admin@123456', 'system_admin')
        _create_test_user(db, 'existing', 'Test@123456', 'test_engineer')
        token = _get_admin_token(client)

        res = client.post('/api/user', headers={'Authorization': f'Bearer {token}'}, json={
            'username': 'existing',
            'password': 'Test@123456',
            'role': 'test_engineer'
        })
        assert res.status_code == 400
        data = res.get_json()
        assert '已存在' in data['msg']

    def test_create_user_weak_password(self, client, app_context):
        """密码太短返回 400"""
        from models import db
        _init_roles_and_permissions(db)
        _create_test_user(db, 'admin', 'Admin@123456', 'system_admin')
        token = _get_admin_token(client)

        res = client.post('/api/user', headers={'Authorization': f'Bearer {token}'}, json={
            'username': 'weakpass',
            'password': '123',
            'role': 'test_engineer'
        })
        assert res.status_code == 400
        data = res.get_json()
        assert '至少8位' in data['msg']

    def test_create_user_invalid_role(self, client, app_context):
        """无效角色返回 400"""
        from models import db
        _init_roles_and_permissions(db)
        _create_test_user(db, 'admin', 'Admin@123456', 'system_admin')
        token = _get_admin_token(client)

        res = client.post('/api/user', headers={'Authorization': f'Bearer {token}'}, json={
            'username': 'badrole',
            'password': 'Test@123456',
            'role': 'nonexistent_role'
        })
        assert res.status_code == 400
        data = res.get_json()
        assert '无效' in data['msg']

    def test_create_user_non_admin(self, client, app_context):
        """非管理员创建用户返回 403"""
        from models import db
        _init_roles_and_permissions(db)
        _create_test_user(db, 'engineer', 'Test@123456', 'test_engineer')
        login_res = client.post('/api/auth/login', json={'username': 'engineer', 'password': 'Test@123456'})
        token = login_res.get_json()['data']['token']

        res = client.post('/api/user', headers={'Authorization': f'Bearer {token}'}, json={
            'username': 'shouldfail',
            'password': 'Test@123456',
            'role': 'test_engineer'
        })
        assert res.status_code == 403


class TestUserUpdate:
    """测试编辑用户"""

    def test_update_user_success(self, client, app_context):
        """编辑用户信息"""
        from models import db
        _init_roles_and_permissions(db)
        _create_test_user(db, 'admin', 'Admin@123456', 'system_admin')
        user = _create_test_user(db, 'target', 'Test@123456', 'test_engineer')
        token = _get_admin_token(client)

        res = client.put(f'/api/user/{user.id}', headers={'Authorization': f'Bearer {token}'}, json={
            'email': 'updated@test.com',
            'phone': '13900139000',
            'department': '架构部',
            'description': '已更新'
        })
        assert res.status_code == 200
        data = res.get_json()
        assert '更新成功' in data['msg']

        # 验证更新
        from models import User
        updated = User.query.get(user.id)
        assert updated.email == 'updated@test.com'
        assert updated.phone == '13900139000'
        assert updated.department == '架构部'

    def test_update_user_not_found(self, client, app_context):
        """更新不存在的用户返回 404"""
        from models import db
        _init_roles_and_permissions(db)
        _create_test_user(db, 'admin', 'Admin@123456', 'system_admin')
        token = _get_admin_token(client)

        res = client.put('/api/user/99999', headers={'Authorization': f'Bearer {token}'}, json={
            'email': 'test@test.com'
        })
        assert res.status_code == 404


class TestResetPassword:
    """测试重置密码"""

    def test_reset_password_success(self, client, app_context):
        """管理员重置密码"""
        from models import db
        _init_roles_and_permissions(db)
        _create_test_user(db, 'admin', 'Admin@123456', 'system_admin')
        user = _create_test_user(db, 'target', 'Test@123456', 'test_engineer')
        token = _get_admin_token(client)

        res = client.put(f'/api/user/{user.id}/password', headers={'Authorization': f'Bearer {token}'}, json={
            'password': 'NewPassword@789'
        })
        assert res.status_code == 200
        data = res.get_json()
        assert '重置成功' in data['msg']

        # 验证新密码可登录
        login_res = client.post('/api/auth/login', json={'username': 'target', 'password': 'NewPassword@789'})
        assert login_res.status_code == 200

    def test_reset_password_too_short(self, client, app_context):
        """密码太短返回 400"""
        from models import db
        _init_roles_and_permissions(db)
        _create_test_user(db, 'admin', 'Admin@123456', 'system_admin')
        user = _create_test_user(db, 'target', 'Test@123456', 'test_engineer')
        token = _get_admin_token(client)

        res = client.put(f'/api/user/{user.id}/password', headers={'Authorization': f'Bearer {token}'}, json={
            'password': '123'
        })
        assert res.status_code == 400
        data = res.get_json()
        assert '至少8位' in data['msg']

    def test_reset_password_not_found(self, client, app_context):
        """重置不存在的用户密码返回 404"""
        from models import db
        _init_roles_and_permissions(db)
        _create_test_user(db, 'admin', 'Admin@123456', 'system_admin')
        token = _get_admin_token(client)

        res = client.put('/api/user/99999/password', headers={'Authorization': f'Bearer {token}'}, json={
            'password': 'NewPassword@789'
        })
        assert res.status_code == 404


class TestChangeRole:
    """测试修改角色"""

    def test_change_role_success(self, client, app_context):
        """修改用户角色"""
        from models import db
        _init_roles_and_permissions(db)
        _create_test_user(db, 'admin', 'Admin@123456', 'system_admin')
        user = _create_test_user(db, 'target', 'Test@123456', 'test_engineer')
        token = _get_admin_token(client)

        res = client.put(f'/api/user/{user.id}/role', headers={'Authorization': f'Bearer {token}'}, json={
            'role': 'test_architect'
        })
        assert res.status_code == 200
        data = res.get_json()
        assert data['data']['role'] == 'test_architect'

        # 验证数据库
        from models import User
        updated = User.query.get(user.id)
        assert updated.role == 'test_architect'

    def test_change_role_cannot_change_self(self, client, app_context):
        """不能修改自己的角色"""
        from models import db
        _init_roles_and_permissions(db)
        admin = _create_test_user(db, 'admin', 'Admin@123456', 'system_admin')
        token = _get_admin_token(client)

        res = client.put(f'/api/user/{admin.id}/role', headers={'Authorization': f'Bearer {token}'}, json={
            'role': 'test_engineer'
        })
        assert res.status_code == 403
        data = res.get_json()
        assert '不能修改自己的角色' in data['msg']

    def test_change_role_invalid_role(self, client, app_context):
        """无效角色返回 400"""
        from models import db
        _init_roles_and_permissions(db)
        _create_test_user(db, 'admin', 'Admin@123456', 'system_admin')
        user = _create_test_user(db, 'target', 'Test@123456', 'test_engineer')
        token = _get_admin_token(client)

        res = client.put(f'/api/user/{user.id}/role', headers={'Authorization': f'Bearer {token}'}, json={
            'role': 'bad_role'
        })
        assert res.status_code == 400
        data = res.get_json()
        assert '无效' in data['msg']

    def test_change_role_user_not_found(self, client, app_context):
        """修改不存在的用户角色返回 404"""
        from models import db
        _init_roles_and_permissions(db)
        _create_test_user(db, 'admin', 'Admin@123456', 'system_admin')
        token = _get_admin_token(client)

        res = client.put('/api/user/99999/role', headers={'Authorization': f'Bearer {token}'}, json={
            'role': 'test_engineer'
        })
        assert res.status_code == 404


class TestToggleStatus:
    """测试启用/禁用账户"""

    def test_disable_user(self, client, app_context):
        """禁用用户"""
        from models import db
        _init_roles_and_permissions(db)
        _create_test_user(db, 'admin', 'Admin@123456', 'system_admin')
        user = _create_test_user(db, 'target', 'Test@123456', 'test_engineer', status=True)
        token = _get_admin_token(client)

        res = client.put(f'/api/user/{user.id}/status', headers={'Authorization': f'Bearer {token}'}, json={
            'status': False
        })
        assert res.status_code == 200
        data = res.get_json()
        assert data['data']['status'] == False

        # 验证登录被阻止
        login_res = client.post('/api/auth/login', json={'username': 'target', 'password': 'Test@123456'})
        assert login_res.status_code == 403

    def test_enable_user(self, client, app_context):
        """启用用户"""
        from models import db
        _init_roles_and_permissions(db)
        _create_test_user(db, 'admin', 'Admin@123456', 'system_admin')
        user = _create_test_user(db, 'target', 'Test@123456', 'test_engineer', status=False)
        token = _get_admin_token(client)

        res = client.put(f'/api/user/{user.id}/status', headers={'Authorization': f'Bearer {token}'}, json={
            'status': True
        })
        assert res.status_code == 200
        data = res.get_json()
        assert data['data']['status'] == True

        # 验证可以登录
        login_res = client.post('/api/auth/login', json={'username': 'target', 'password': 'Test@123456'})
        assert login_res.status_code == 200

    def test_disable_self(self, client, app_context):
        """不能禁用自己"""
        from models import db
        _init_roles_and_permissions(db)
        admin = _create_test_user(db, 'admin', 'Admin@123456', 'system_admin')
        token = _get_admin_token(client)

        res = client.put(f'/api/user/{admin.id}/status', headers={'Authorization': f'Bearer {token}'}, json={
            'status': False
        })
        assert res.status_code == 403
        data = res.get_json()
        assert '不能禁用自己' in data['msg']


class TestDeleteUser:
    """测试删除用户"""

    def test_delete_user_success(self, client, app_context):
        """删除用户（软删除）"""
        from models import db
        _init_roles_and_permissions(db)
        _create_test_user(db, 'admin', 'Admin@123456', 'system_admin')
        user = _create_test_user(db, 'victim', 'Test@123456', 'test_engineer')
        token = _get_admin_token(client)

        res = client.delete(f'/api/user/{user.id}', headers={'Authorization': f'Bearer {token}'})
        assert res.status_code == 200
        data = res.get_json()
        assert '已删除' in data['msg']

        # 验证被软删除（status=False）
        from models import User
        deleted = User.query.get(user.id)
        assert deleted.status == False

    def test_delete_self(self, client, app_context):
        """不能删除自己"""
        from models import db
        _init_roles_and_permissions(db)
        admin = _create_test_user(db, 'admin', 'Admin@123456', 'system_admin')
        token = _get_admin_token(client)

        res = client.delete(f'/api/user/{admin.id}', headers={'Authorization': f'Bearer {token}'})
        assert res.status_code == 403
        data = res.get_json()
        assert '不能删除自己' in data['msg']

    def test_delete_not_found(self, client, app_context):
        """删除不存在的用户返回 404"""
        from models import db
        _init_roles_and_permissions(db)
        _create_test_user(db, 'admin', 'Admin@123456', 'system_admin')
        token = _get_admin_token(client)

        res = client.delete('/api/user/99999', headers={'Authorization': f'Bearer {token}'})
        assert res.status_code == 404


class TestRolesAndPermissions:
    """测试角色与权限查询"""

    def test_list_roles(self, client, app_context):
        """获取角色列表（已登录即可）"""
        from models import db
        _init_roles_and_permissions(db)
        _create_test_user(db, 'admin', 'Admin@123456', 'system_admin')
        token = _get_admin_token(client)

        res = client.get('/api/user/roles', headers={'Authorization': f'Bearer {token}'})
        assert res.status_code == 200
        data = res.get_json()
        assert data['code'] == 200
        assert len(data['data']) == 3
        role_codes = [r['role_code'] for r in data['data']]
        assert 'system_admin' in role_codes
        assert 'test_architect' in role_codes
        assert 'test_engineer' in role_codes

    def test_list_permissions(self, client, app_context):
        """获取权限列表（需 admin）"""
        from models import db
        _init_roles_and_permissions(db)
        _create_test_user(db, 'admin', 'Admin@123456', 'system_admin')
        token = _get_admin_token(client)

        res = client.get('/api/user/permissions', headers={'Authorization': f'Bearer {token}'})
        assert res.status_code == 200
        data = res.get_json()
        assert data['code'] == 200
        assert len(data['data']) >= 9

    def test_list_permissions_non_admin(self, client, app_context):
        """非管理员获取权限列表返回 403"""
        from models import db
        _init_roles_and_permissions(db)
        _create_test_user(db, 'engineer', 'Test@123456', 'test_engineer')
        login_res = client.post('/api/auth/login', json={'username': 'engineer', 'password': 'Test@123456'})
        token = login_res.get_json()['data']['token']

        res = client.get('/api/user/permissions', headers={'Authorization': f'Bearer {token}'})
        assert res.status_code == 403

    def test_get_role_permissions(self, client, app_context):
        """获取某角色的权限"""
        from models import db
        _init_roles_and_permissions(db)
        _create_test_user(db, 'admin', 'Admin@123456', 'system_admin')
        token = _get_admin_token(client)

        role = db.session.query(db.Model.metadata.tables['roles']).first()
        res = client.get(f'/api/user/roles/{role.id}/permissions', headers={'Authorization': f'Bearer {token}'})
        assert res.status_code == 200
        data = res.get_json()
        assert data['code'] == 200

    def test_get_role_permissions_role_not_found(self, client, app_context):
        """获取不存在的角色权限返回 404"""
        from models import db
        _init_roles_and_permissions(db)
        _create_test_user(db, 'admin', 'Admin@123456', 'system_admin')
        token = _get_admin_token(client)

        res = client.get('/api/user/roles/99999/permissions', headers={'Authorization': f'Bearer {token}'})
        assert res.status_code == 404
