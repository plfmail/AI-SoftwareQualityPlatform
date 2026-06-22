"""
pytest 配置文件 — 强制使用 SQLite 内存数据库 + 自动绕过认证
"""
import sys
import os
from functools import wraps

os.environ['TESTING'] = 'true'

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# 必须在导入 app 之前覆盖 config 防止 MySQL 连接
from config import Config
Config.SQLALCHEMY_DATABASE_URI = 'sqlite:///:memory:'

from flask import g
from app import app, db

app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///:memory:'
app.config['TESTING'] = True

import pytest


# ═══════════════════════════════════════════════════════════
# 绕过认证
# 因为 app.py 导入时所有 blueprint 的 @login_required 已执行，
# 所以需要两步：(1) patch 模块级函数 (2) re-wrap Flask view_functions
# ═══════════════════════════════════════════════════════════

import api.auth as _auth


def _make_test_user():
    from models import User
    return User(id=1, username='test_admin', role='system_admin',
                status=True)


def _bypass_auth(f):
    """注入 mock 用户后直接执行原函数"""
    @wraps(f)
    def decorated(*args, **kwargs):
        g.current_user = _make_test_user()
        return f(*args, **kwargs)
    return decorated


# Step 1: patch api.auth 模块级函数（后续 import 用）
_auth.login_required = _bypass_auth
_auth.admin_required = _bypass_auth

# Step 1b: 各模块自己 namespace 里的 login_required/admin_required 已是旧拷贝
# 必须追进去改，否则 test_file 里 `test_app.register_blueprint(script_bp)`
# 注册的仍然是旧装饰器包裹的 view function
import api.script as _ascript
import api.nmap as _anmap
import api.user as _auser
import api.prompt as _aprompt
import api.chat as _achat
import api.log as _alog
_ascript.login_required = _bypass_auth
_anmap.login_required = _bypass_auth
_auser.login_required = _bypass_auth
_auser.admin_required = _bypass_auth
_aprompt.login_required = _bypass_auth
_achat.login_required = _bypass_auth
_alog.login_required = _bypass_auth


# Step 2: re-wrap Flask app 中已被旧装饰器包裹的 view functions
_AUTH_SKIP_PREFIXES = ('auth.', 'health.')

for endpoint, view_func in list(app.view_functions.items()):
    if any(endpoint.startswith(p) for p in _AUTH_SKIP_PREFIXES):
        continue
    # 找到最原始的函数（跳过所有装饰器层）
    unwrapped = view_func
    while hasattr(unwrapped, '__wrapped__'):
        unwrapped = unwrapped.__wrapped__
    app.view_functions[endpoint] = _bypass_auth(unwrapped)


# ═══════════════════════════════════════════════════════════
# 测试模式：_login_via_portal → 本地 bcrypt 验证
# ═══════════════════════════════════════════════════════════
import bcrypt


def _test_login_via_portal(username, password):
    from models import User
    from api.auth import generate_token, get_role_permissions

    user = User.query.filter_by(username=username).first()
    if not user:
        return False, '用户名或密码错误'
    # 不在这里判断 status，交给 login() 的 if not user.status: 处理
    if not bcrypt.checkpw(password.encode('utf-8'), user.password_hash.encode('utf-8')):
        return False, '用户名或密码错误'

    menus, permissions = get_role_permissions(user.role)
    token = generate_token(user, menus, permissions)
    return True, {
        'token': token,
        'user': {
            'id': user.id, 'username': user.username,
            'email': user.email or '', 'phone': user.phone or '',
            'department': user.department or '', 'role': user.role
        }
    }


_auth._login_via_portal = _test_login_via_portal


# ═══════════════════════════════════════════════════════════
# SQLite 类型兼容：MySQL BIGINT / BIGINT UNSIGNED → INTEGER
# ═══════════════════════════════════════════════════════════
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.types import BigInteger
from sqlalchemy.dialects.mysql import BIGINT


@compiles(BigInteger, 'sqlite')
@compiles(BIGINT, 'sqlite')
def _compile_bigint_sqlite(type_, compiler, **kw):
    return compiler.visit_INTEGER(type_, **kw)


# ═══════════════════════════════════════════════════════════
# 各测试文件 app() fixture 注册 blueprint 后调用此函数
# 因为蓝图里的 view function 在 app.py 导入时已被旧 login_required
# 包裹，test_app.register_blueprint() 后需要用 bypass 重新包裹
# ═══════════════════════════════════════════════════════════

_AUTH_SKIP = frozenset({'api.auth', 'api.health', 'flask', 'static'})


def _patch_test_app_auth(test_app):
    """Re-wrap test_app 里所有非 auth/health 路由的 view function"""
    for rule in test_app.url_map.iter_rules():
        endpoint = rule.endpoint
        bp_name = endpoint.split('.')[0] if '.' in endpoint else ''
        if bp_name in _AUTH_SKIP or endpoint.startswith('_flask'):
            continue
        if endpoint not in test_app.view_functions:
            continue
        view_func = test_app.view_functions[endpoint]
        # 跳过已被我们的 bypass 包裹的函数（避免双重包裹）
        if hasattr(view_func, '__wrapped__') and view_func.__name__ == 'decorated':
            # 是 bypass_auth 的返回 → 已经处理过
            continue
        # 展开旧装饰器层，找到最原始的函数
        unwrapped = view_func
        while hasattr(unwrapped, '__wrapped__'):
            unwrapped = unwrapped.__wrapped__
        test_app.view_functions[endpoint] = _bypass_auth(unwrapped)


# ═══════════════════════════════════════════════════════════
# Fixtures
# ═══════════════════════════════════════════════════════════

@pytest.fixture(scope='function')
def app_context():
    """应用上下文"""
    with app.app_context():
        db.create_all()
        yield
        db.session.remove()
        db.drop_all()


@pytest.fixture(scope='function')
def _db():
    """数据库 fixture"""
    with app.app_context():
        db.create_all()
        yield db
        db.session.remove()
        db.drop_all()
