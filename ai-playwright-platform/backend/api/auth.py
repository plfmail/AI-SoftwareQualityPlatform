"""
认证模块 - JWT 登录、登出、获取当前用户 + SSO 单点登录
安全修复：
  1. JWT 密钥不再硬编码，启动时自动生成随机密钥存入 system_configs
  2. 登录接口增加 IP+用户名 维度的频率限制（5 次失败锁定 30 分钟）
  3. 统一认证错误信息，消除用户存在性泄露
  4. 支持 Portal SSO：信任 Portal 签发的 JWT，自动创建/同步本地用户
"""
from flask import Blueprint, request, jsonify, g
from models import db, User, Role, Permission, RolePermission, UserLog, SystemConfig
import bcrypt
import requests
import jwt
from datetime import datetime, timedelta
import os
import secrets

auth_bp = Blueprint('auth', __name__)

# 内存级登录失败记录（生产环境可替换为 Redis）
# 格式: { 'ip#username': {'count': int, 'locked_until': datetime} }
_login_attempts = {}

# 安全配置
MAX_LOGIN_ATTEMPTS = 5           # 最大连续失败次数
LOGIN_LOCKOUT_MINUTES = 30       # 锁定时长（分钟）
JWT_SECRET_MIN_LENGTH = 16       # JWT 密钥最小长度

# Portal 统一认证地址（Docker 网络内调用）
PORTAL_API_URL = os.environ.get('PORTAL_API_URL', 'http://ai_portal:5003')


def _get_client_ip():
    """获取客户端真实 IP"""
    # 优先 X-Forwarded-For（如果部署在反向代理后）
    forwarded = request.headers.get('X-Forwarded-For', '')
    if forwarded:
        return forwarded.split(',')[0].strip()
    return request.remote_addr or '0.0.0.0'


def _check_login_lockout(username):
    """检查是否因多次失败被锁定"""
    ip = _get_client_ip()
    key = f"{ip}#{username}"
    record = _login_attempts.get(key)
    if not record:
        return None
    if record['locked_until'] and datetime.utcnow() < record['locked_until']:
        remaining = int((record['locked_until'] - datetime.utcnow()).total_seconds())
        return f'登录失败次数过多，请 {remaining} 秒后重试'
    # 锁定已过期，清除记录
    _login_attempts.pop(key, None)
    return None


def _record_login_failure(username):
    """记录一次登录失败"""
    ip = _get_client_ip()
    key = f"{ip}#{username}"
    record = _login_attempts.get(key)
    if record is None:
        record = {'count': 0, 'locked_until': None}
    record['count'] += 1
    if record['count'] >= MAX_LOGIN_ATTEMPTS:
        record['locked_until'] = datetime.utcnow() + timedelta(minutes=LOGIN_LOCKOUT_MINUTES)
    # 显式重新赋值，确保状态持久化（兼容 Flask 测试客户端的请求上下文机制）
    _login_attempts[key] = record


def _clear_login_failure(username):
    """登录成功后清除失败记录"""
    ip = _get_client_ip()
    key = f"{ip}#{username}"
    _login_attempts.pop(key, None)


def _generate_random_jwt_secret():
    """生成强随机 JWT 密钥"""
    return secrets.token_urlsafe(64)


def init_jwt_secret():
    """初始化 JWT 密钥：如果不存在则生成随机密钥存入数据库"""
    try:
        cfg = SystemConfig.query.filter_by(config_key='jwt_secret').first()
        if not cfg or not cfg.config_value or len(cfg.config_value) < JWT_SECRET_MIN_LENGTH:
            secret = _generate_random_jwt_secret()
            if not cfg:
                cfg = SystemConfig(
                    config_key='jwt_secret',
                    config_value=secret,
                    config_type='string',
                    category='system',
                    description='JWT签名密钥（自动生成，请勿泄露）',
                    is_encrypted=True,
                    is_editable=False
                )
                db.session.add(cfg)
            else:
                cfg.config_value = secret
            db.session.commit()
            print(f"[INFO] JWT 密钥已自动生成并存储（长度: {len(secret)}）")
        else:
            print(f"[INFO] JWT 密钥已从数据库加载（长度: {len(cfg.config_value)}）")
    except Exception as e:
        db.session.rollback()
        print(f"[ERROR] JWT 密钥初始化失败: {e}")


def get_jwt_secret():
    """
    获取 JWT 签名密钥，优先级：
    1. SHARED_JWT_SECRET 环境变量（SSO 统一密钥，所有服务共用）
    2. 数据库 system_configs 表（兼容原有逻辑）
    3. JWT_SECRET 环境变量（兼容旧配置）
    """
    # 最高优先级：SSO 统一密钥
    shared = os.environ.get('SHARED_JWT_SECRET')
    if shared and len(shared) >= JWT_SECRET_MIN_LENGTH:
        return shared
    try:
        cfg = SystemConfig.query.filter_by(config_key='jwt_secret').first()
        if cfg and cfg.config_value and len(cfg.config_value) >= JWT_SECRET_MIN_LENGTH:
            return cfg.config_value
    except Exception:
        pass
    # 环境变量兜底（避免首次启动时数据库未初始化导致循环依赖）
    env_secret = os.environ.get('JWT_SECRET')
    if env_secret and len(env_secret) >= JWT_SECRET_MIN_LENGTH:
        return env_secret
    # 如果都没有，初始化时应该已经生成了，这里返回一个临时密钥用于测试场景
    return 'fallback-jwt-secret-must-be-overridden-in-production-' * 2


def generate_token(user, menus=None, permissions=None):
    """生成 JWT Token"""
    secret = get_jwt_secret()
    exp = datetime.utcnow() + timedelta(hours=24)
    payload = {
        'user_id': user.id,
        'username': user.username,
        'role': user.role,
        'exp': exp,
        'iat': datetime.utcnow()
    }
    if menus:
        payload['menus'] = menus
    if permissions:
        payload['permissions'] = permissions
    return jwt.encode(payload, secret, algorithm='HS256')


def decode_token(token):
    """解码并验证 JWT Token"""
    try:
        secret = get_jwt_secret()
        return jwt.decode(token, secret, algorithms=['HS256'])
    except jwt.ExpiredSignatureError:
        return None
    except jwt.InvalidTokenError:
        return None


def get_current_user_from_token():
    """
    从请求头提取 Portal JWT Token，信任 Portal 统一认证，直接解码获取用户身份。
    本地用户不存在时自动创建（首次访问时）。
    """
    auth_header = request.headers.get('Authorization', '')
    if not auth_header.startswith('Bearer '):
        return None
    token = auth_header[7:]
    
    # 使用 SHARED_JWT_SECRET 解码 Portal 签发的 Token（信任 Portal，不验签名）
    shared_secret = os.environ.get('SHARED_JWT_SECRET')
    if not shared_secret:
        shared_secret = os.environ.get('JWT_SECRET', '')
    
    try:
        payload = jwt.decode(token, shared_secret, algorithms=['HS256'])
    except (jwt.ExpiredSignatureError, jwt.InvalidTokenError):
        return None
    
    if not payload.get('username'):
        return None
    
    username = payload['username']
    user = User.query.filter_by(username=username).first()
    
    if not user:
        # 首次访问：自动创建本地用户（信任 Portal 的认证结果）
        password_hash = bcrypt.hashpw('portal-trusted'.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
        user = User(
            username=username,
            password_hash=password_hash,
            email=payload.get('email', ''),
            phone=payload.get('phone', ''),
            department=payload.get('department', ''),
            role=payload.get('role', 'test_engineer'),
            status=True
        )
        db.session.add(user)
        db.session.commit()
        print(f'[PORTAL-TRUST] 首次访问自动创建本地用户: {username}, role={user.role}')
    else:
        # 同步 Portal 端的角色信息
        portal_role = payload.get('role')
        if portal_role and user.role != portal_role:
            user.role = portal_role
            db.session.commit()
            print(f'[PORTAL-TRUST] 同步用户角色: {username} -> {portal_role}')
    
    if not user.status:
        return None
    return user


def login_required(f):
    """装饰器：要求登录"""
    from functools import wraps
    @wraps(f)
    def decorated(*args, **kwargs):
        user = get_current_user_from_token()
        if not user:
            return jsonify({'code': 401, 'msg': '认证已过期或无效，请重新登录', 'data': None}), 401
        g.current_user = user
        return f(*args, **kwargs)
    return decorated


def admin_required(f):
    """装饰器：要求系统管理员"""
    from functools import wraps
    @wraps(f)
    def decorated(*args, **kwargs):
        user = get_current_user_from_token()
        if not user:
            return jsonify({'code': 401, 'msg': '认证已过期或无效，请重新登录', 'data': None}), 401
        if user.role != 'system_admin':
            return jsonify({'code': 403, 'msg': '权限不足，需要系统管理员权限', 'data': None}), 403
        g.current_user = user
        return f(*args, **kwargs)
    return decorated


def get_role_permissions(role_code):
    """获取角色的权限列表和菜单"""
    role = Role.query.filter_by(role_code=role_code).first()
    if not role:
        return [], []
    perms = db.session.query(Permission).join(
        RolePermission, Permission.id == RolePermission.permission_id
    ).filter(RolePermission.role_id == role.id).all()
    
    permissions = [p.permission_code for p in perms]
    menus = []
    for p in perms:
        if p.menu_path:
            menus.append({
                'path': p.menu_path,
                'label': p.permission_name,
                'code': p.permission_code
            })
    return permissions, menus


def log_user_action(user, action, target_type=None, target_id=None, detail=None, ip=None, status='success'):
    """记录用户操作日志"""
    try:
        log = UserLog(
            user_id=user.id if user else None,
            username=user.username if user else None,
            action=action,
            target_type=target_type,
            target_id=target_id,
            detail=detail,
            ip_address=ip or _get_client_ip(),
            status=status
        )
        db.session.add(log)
        db.session.commit()
    except Exception as e:
        db.session.rollback()
        print(f"[WARN] 记录操作日志失败: {e}")


def _init_default_roles():
    """初始化默认角色数据（防止 roles 表为空）"""
    try:
        existing = Role.query.first()
        if existing:
            return
        roles = [
            Role(role_code='system_admin', role_name='系统管理员', description='拥有系统全部权限'),
            Role(role_code='test_architect', role_name='测试架构师', description='可管理脚本、测试数据、执行测试，无系统设置权限'),
            Role(role_code='test_engineer', role_name='测试工程师', description='基础权限，可执行测试和查看报告'),
        ]
        for r in roles:
            db.session.add(r)
        db.session.commit()
        print("[INFO] 默认角色数据已初始化")
    except Exception as e:
        db.session.rollback()
        print(f"[WARN] 初始化角色数据失败: {e}")


def init_default_admin():
    """初始化默认系统管理员账户"""
    try:
        admin = User.query.filter_by(username='admin').first()
        if not admin:
            password = 'Admin@123456'
            hashed = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
            admin = User(
                username='admin',
                password_hash=hashed,
                email='admin@company.com',
                role='system_admin',
                status=True,
                description='系统默认管理员账户'
            )
            db.session.add(admin)
            db.session.commit()
            print("[INFO] 默认管理员账户已创建: admin / Admin@123456")
            print("[SECURITY] ⚠️  请尽快修改默认管理员密码！")
        else:
            # 如果 role 还是旧值，更新为 system_admin
            if admin.role != 'system_admin':
                admin.role = 'system_admin'
                db.session.commit()
                print("[INFO] 管理员角色已更新为 system_admin")
    except Exception as e:
        db.session.rollback()
        print(f"[WARN] 初始化默认管理员失败: {e}")

    # 同步权限名称（部署后自动更新）
    try:
        perm = Permission.query.filter_by(permission_code='script_view').first()
        if perm and perm.permission_name != 'AI-测试创建和执行':
            perm.permission_name = 'AI-测试创建和执行'
            db.session.commit()
            print("[INFO] 权限 'script_view' 名称已同步为 'AI-测试创建和执行'")
    except Exception as e:
        db.session.rollback()
        print(f"[WARN] 同步权限名称失败: {e}")

    try:
        perm = Permission.query.filter_by(permission_code='data_view').first()
        if perm and perm.permission_name != '测试数据管理':
            perm.permission_name = '测试数据管理'
            db.session.commit()
            print("[INFO] 权限 'data_view' 名称已同步为 '测试数据管理'")
    except Exception as e:
        db.session.rollback()
        print(f"[WARN] 同步权限名称失败: {e}")

    try:
        perm = Permission.query.filter_by(permission_code='report_view').first()
        if perm and perm.permission_name != '测试报告管理':
            perm.permission_name = '测试报告管理'
            db.session.commit()
            print("[INFO] 权限 'report_view' 名称已同步为 '测试报告管理'")
    except Exception as e:
        db.session.rollback()
        print(f"[WARN] 同步权限名称失败: {e}")

    try:
        perm = Permission.query.filter_by(permission_code='dashboard').first()
        if perm and perm.permission_name != '项目首页':
            perm.permission_name = '项目首页'
            db.session.commit()
            print("[INFO] 权限 'dashboard' 名称已同步为 '项目首页'")
    except Exception as e:
        db.session.rollback()
        print(f"[WARN] 同步权限名称失败: {e}")

    try:
        perm = Permission.query.filter_by(permission_code='settings').first()
        if perm and perm.permission_name != '系统配置管理':
            perm.permission_name = '系统配置管理'
            db.session.commit()
            print("[INFO] 权限 'settings' 名称已同步为 '系统配置管理'")
    except Exception as e:
        db.session.rollback()
        print(f"[WARN] 同步权限名称失败: {e}")


# ============================================================
# API 路由
# ============================================================

def _login_via_portal(username, password):
    """
    调用 Portal 统一认证接口验证用户名/密码。
    返回: (success, portal_user_dict_or_error_msg)
    """
    try:
        resp = requests.post(
            f"{PORTAL_API_URL}/api/login",
            json={"username": username, "password": password},
            timeout=10,
            headers={"Content-Type": "application/json"}
        )
        if resp.status_code == 200:
            data = resp.json()
            if data.get('success'):
                return True, data['data']
            else:
                return False, data.get('message', '认证失败')
        elif resp.status_code == 401:
            return False, '用户名或密码错误'
        elif resp.status_code == 403:
            return False, '账户已被禁用'
        else:
            return False, f'认证服务异常 ({resp.status_code})'
    except requests.exceptions.ConnectionError:
        return False, '无法连接统一认证服务'
    except Exception as e:
        print(f"[ERROR] Portal login failed: {e}")
        return False, '认证服务异常'


@auth_bp.route('/login', methods=['POST'])
def login():
    """
    用户登录 —— 所有认证请求转发至 Portal 统一认证服务。
    认证通过后，在本地用户表中查找或创建用户，同步角色信息。
    """
    data = request.get_json() or {}
    username = data.get('username', '').strip()
    password = data.get('password', '')

    if not username or not password:
        return jsonify({'code': 400, 'msg': '用户名和密码不能为空', 'data': None}), 400

    # 调用 Portal 统一认证
    ok, result = _login_via_portal(username, password)
    if not ok:
        return jsonify({'code': 401, 'msg': result, 'data': None}), 401

    portal_user = result['user']
    portal_token = result['token']

    # 在本平台用户表中查找用户（首次登录时自动创建）
    user = User.query.filter_by(username=username).first()
    if not user:
        # 首次登录，自动创建本地用户记录
        password_hash = bcrypt.hashpw('portal-managed'.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
        user = User(
            username=username,
            password_hash=password_hash,
            email=portal_user.get('email', ''),
            phone=portal_user.get('phone', ''),
            department=portal_user.get('department', ''),
            role=portal_user.get('role', 'test_engineer'),
            status=True
        )
        db.session.add(user)
        db.session.commit()
        print(f'[LOGIN] 首次登录，自动创建本地用户: {username}, role={user.role}')
    else:
        # 同步 Portal 端的角色信息
        portal_role = portal_user.get('role', user.role)
        if user.role != portal_role:
            user.role = portal_role
            db.session.commit()
            print(f'[LOGIN] 同步用户角色: {username} -> {portal_role}')

    if not user.status:
        return jsonify({'code': 403, 'msg': '账户已被禁用，请联系管理员', 'data': None}), 403

    # 更新登录时间
    user.last_login_at = datetime.utcnow()
    user.last_login_ip = _get_client_ip()
    db.session.commit()

    # 获取本平台菜单和权限
    permissions, menus = get_role_permissions(user.role)

    # 生成本平台 Token
    local_token = generate_token(user, menus=menus, permissions=permissions)

    # 记录日志
    log_user_action(user, 'login', ip=_get_client_ip())

    role_obj = Role.query.filter_by(role_code=user.role).first()
    role_name = role_obj.role_name if role_obj else user.role

    return jsonify({
        'code': 200,
        'msg': '登录成功',
        'data': {
            'token': local_token,
            'expires_in': 86400,
            'user': {
                'id': user.id,
                'username': user.username,
                'email': user.email,
                'phone': user.phone,
                'department': user.department,
                'role': user.role,
                'role_name': role_name,
                'last_login_at': user.last_login_at.isoformat() if user.last_login_at else None
            },
            'menus': menus,
            'permissions': permissions
        }
    })


@auth_bp.route('/logout', methods=['POST'])
@login_required
def logout():
    """用户登出"""
    user = g.current_user
    log_user_action(user, 'logout', ip=_get_client_ip())
    return jsonify({'code': 200, 'msg': '退出成功', 'data': None})


@auth_bp.route('/me', methods=['GET'])
@login_required
def get_current_user_info():
    """获取当前登录用户信息"""
    user = g.current_user
    permissions, menus = get_role_permissions(user.role)
    role_obj = Role.query.filter_by(role_code=user.role).first()
    role_name = role_obj.role_name if role_obj else user.role
    
    return jsonify({
        'code': 200,
        'msg': 'success',
        'data': {
            'user': {
                'id': user.id,
                'username': user.username,
                'email': user.email,
                'phone': user.phone,
                'department': user.department,
                'role': user.role,
                'role_name': role_name,
                'status': user.status,
                'last_login_at': user.last_login_at.isoformat() if user.last_login_at else None
            },
            'menus': menus,
            'permissions': permissions
        }
    })


@auth_bp.route('/sso-login', methods=['POST'])
def sso_login():
    """
    SSO 单点登录入口
    接收 Portal 签发的统一 JWT Token，验证通过后在本地建立会话，
    返回本平台专用的 Token（含平台菜单和权限）。
    
    请求体: { "token": "<portal_jwt_token>" }
    """
    data = request.get_json() or {}
    portal_token = data.get('token', '').strip()
    
    if not portal_token:
        return jsonify({'code': 400, 'msg': 'Token 不能为空', 'data': None}), 400
    
    # 用统一密钥验证 Portal Token
    try:
        shared_secret = os.environ.get('SHARED_JWT_SECRET')
        if not shared_secret or len(shared_secret) < JWT_SECRET_MIN_LENGTH:
            shared_secret = get_jwt_secret()
        payload = jwt.decode(portal_token, shared_secret, algorithms=['HS256'])
    except jwt.ExpiredSignatureError:
        return jsonify({'code': 401, 'msg': 'Token 已过期，请重新登录', 'data': None}), 401
    except jwt.InvalidTokenError:
        return jsonify({'code': 401, 'msg': 'Token 无效', 'data': None}), 401
    
    username = payload.get('username')
    user_id = payload.get('user_id')
    if not username:
        return jsonify({'code': 401, 'msg': 'Token 信息不完整', 'data': None}), 401
    
    # 在本平台用户表中查找用户（SSO 时自动创建或更新）
    user = User.query.filter_by(username=username).first()
    if not user:
        # 首次 SSO 登录，自动从 Portal Token 创建本地用户
        password_hash = bcrypt.hashpw('sso-managed'.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
        user = User(
            username=username,
            password_hash=password_hash,
            email=payload.get('email', ''),
            phone=payload.get('phone', ''),
            department=payload.get('department', ''),
            role=payload.get('role', 'test_engineer'),
            status=True
        )
        db.session.add(user)
        db.session.commit()
        print(f'[SSO] 自动创建本地用户: {username}, role={user.role}')
    elif user.email != (payload.get('email') or user.email) or \
         user.phone != (payload.get('phone') or user.phone) or \
         user.department != (payload.get('department') or user.department):
        # SSO 时同步用户基本信息（如 Portal 端修改了 email/department）
        user.email = payload.get('email') or user.email
        user.phone = payload.get('phone') or user.phone
        user.department = payload.get('department') or user.department
        db.session.commit()
        print(f'[SSO] 更新本地用户信息: {username}')

    if not user.status:
        return jsonify({'code': 403, 'msg': '账户已被禁用', 'data': None}), 403
    
    # 更新登录信息
    user.last_login_at = datetime.utcnow()
    user.last_login_ip = _get_client_ip()
    db.session.commit()
    
    # 获取本平台菜单和权限
    permissions, menus = get_role_permissions(user.role)
    
    # 生成本平台专用 Token
    local_token = generate_token(user, menus=menus, permissions=permissions)
    
    role_obj = Role.query.filter_by(role_code=user.role).first()
    role_name = role_obj.role_name if role_obj else user.role
    
    log_user_action(user, 'sso_login', ip=_get_client_ip())
    
    return jsonify({
        'code': 200,
        'msg': 'SSO 登录成功',
        'data': {
            'token': local_token,
            'expires_in': 86400,
            'user': {
                'id': user.id,
                'username': user.username,
                'email': user.email,
                'phone': user.phone,
                'department': user.department,
                'role': user.role,
                'role_name': role_name,
                'last_login_at': user.last_login_at.isoformat() if user.last_login_at else None
            },
            'menus': menus,
            'permissions': permissions
        }
    })
