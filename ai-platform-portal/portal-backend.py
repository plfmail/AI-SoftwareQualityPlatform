"""
统一认证门户 - Flask后端
提供登录API和用户认证服务
"""
from flask import Flask, request, jsonify
from flask_cors import CORS
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import check_password_hash, generate_password_hash
from datetime import datetime, timedelta
import jwt
import bcrypt
import os
import base64

# Docker SDK（可选，用于服务启停）
try:
    import docker
    _docker_client = docker.from_env()
    _docker_available = True
except Exception:
    _docker_client = None
    _docker_available = False

# 各平台对应的 Docker 容器名映射
PLATFORM_CONTAINERS = {
    'jmeter': ['ai_jmeter_backend', 'ai_jmeter_frontend'],
    'playwright': ['ai_playwright_backend', 'ai_playwright_frontend'],
    'lifengtest': [
        'lifengtest_postgres', 'lifengtest_redis', 'lifengtest_qdrant',
        'lifengtest_django', 'lifengtest_celery_worker', 'lifengtest_celery_beat',
        'lifengtest_frontend', 'lifengtest_mcp'
    ],
}

app = Flask(__name__)
CORS(app)

# 配置
app.config['SECRET_KEY'] = os.environ.get('SHARED_JWT_SECRET') or os.environ.get('SECRET_KEY', 'ai-platform-sso-secret-2026-v1')
app.config['SQLALCHEMY_DATABASE_URI'] = os.environ.get('DATABASE_URL', 'mysql+pymysql://root:root123456@127.0.0.1:3306/auth?charset=utf8mb4')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['TOKEN_EXPIRE_HOURS'] = 24

db = SQLAlchemy(app)

# 用户模型
class User(db.Model):
    __tablename__ = 'users'
    
    id = db.Column(db.BigInteger, primary_key=True, autoincrement=True)
    username = db.Column(db.String(50), nullable=False, unique=True)
    password_hash = db.Column(db.String(255), nullable=False)
    email = db.Column(db.String(100))
    phone = db.Column(db.String(20))
    department = db.Column(db.String(50))
    role = db.Column(db.String(30), default='test_engineer')
    status = db.Column(db.Boolean, default=True)
    last_login_at = db.Column(db.DateTime)
    last_login_ip = db.Column(db.String(50))
    created_at = db.Column(db.TIMESTAMP, default=db.func.current_timestamp())
    updated_at = db.Column(db.TIMESTAMP, default=db.func.current_timestamp(), onupdate=db.func.current_timestamp())
    
    def to_dict(self):
        return {
            'id': self.id,
            'username': self.username,
            'email': self.email,
            'phone': self.phone,
            'department': self.department,
            'role': self.role,
            'status': self.status
        }


def verify_password(password_hash: str, password: str) -> bool:
    """验证 bcrypt 密码哈希"""
    try:
        return bcrypt.checkpw(password.encode('utf-8'), password_hash.encode('utf-8'))
    except Exception:
        return False

def generate_token(user_id, username, email=None, phone=None, department=None, role=None):
    """生成JWT Token（包含完整用户信息，供子平台 SSO 使用）"""
    payload = {
        'user_id': user_id,
        'username': username,
        'email': email or '',
        'phone': phone or '',
        'department': department or '',
        'role': role or 'test_engineer',
        'exp': datetime.utcnow() + timedelta(hours=app.config['TOKEN_EXPIRE_HOURS']),
        'iat': datetime.utcnow()
    }
    return jwt.encode(payload, app.config['SECRET_KEY'], algorithm='HS256')

def verify_token(token):
    """验证JWT Token"""
    try:
        payload = jwt.decode(token, app.config['SECRET_KEY'], algorithms=['HS256'])
        return payload
    except jwt.ExpiredSignatureError:
        return None
    except jwt.InvalidTokenError:
        return None

@app.route('/')
def serve_portal():
    from flask import send_from_directory
    import os
    static_dir = os.path.join(os.path.dirname(__file__), 'static')
    return send_from_directory(static_dir, 'index.html')

@app.route('/api/health', methods=['GET'])
def health_check():
    """健康检查"""
    return jsonify({'status': 'ok', 'service': 'portal-auth'})

@app.route('/api/login', methods=['POST'])
def login():
    """用户登录"""
    data = request.get_json()
    username = data.get('username')
    password = data.get('password')
    
    if not username or not password:
        return jsonify({'success': False, 'message': '用户名和密码不能为空'}), 400
    
    # 查询用户
    user = User.query.filter_by(username=username).first()
    
    if not user:
        return jsonify({'success': False, 'message': '用户名或密码错误'}), 401
    
    if not user.status:
        return jsonify({'success': False, 'message': '账号已被禁用'}), 403
    
    # 验证密码
    if not verify_password(user.password_hash, password):
        return jsonify({'success': False, 'message': '用户名或密码错误'}), 401
    
    # 更新登录信息
    user.last_login_at = datetime.now()
    user.last_login_ip = request.remote_addr
    db.session.commit()
    
    # 生成Token（携带完整用户信息，子平台 SSO 时使用）
    token = generate_token(
        user.id, user.username,
        email=user.email, phone=user.phone,
        department=user.department, role=user.role
    )

    return jsonify({
        'success': True,
        'message': '登录成功',
        'data': {
            'token': token,
            'user': user.to_dict()
        }
    })

@app.route('/api/verify', methods=['POST'])
def verify():
    """验证Token"""
    data = request.get_json()
    token = data.get('token')
    
    if not token:
        return jsonify({'success': False, 'message': 'Token不能为空'}), 400
    
    payload = verify_token(token)
    if not payload:
        return jsonify({'success': False, 'message': 'Token无效或已过期'}), 401
    
    # 查询用户
    user = User.query.get(payload['user_id'])
    if not user or not user.status:
        return jsonify({'success': False, 'message': '用户不存在或已被禁用'}), 403
    
    return jsonify({
        'success': True,
        'data': {
            'user_id': payload['user_id'],
            'username': payload['username'],
            'user': user.to_dict()
        }
    })

@app.route('/api/verify', methods=['GET'])
def verify_get():
    """验证Token (GET) - 供 Nginx auth_request 子请求使用"""
    # 优先从 Authorization header 提取 Bearer token
    auth_header = request.headers.get('Authorization', '')
    token = None
    if auth_header.startswith('Bearer '):
        token = auth_header[7:]
    
    # 备用：从 cookie 读取
    if not token:
        token = request.cookies.get('token')
    
    if not token:
        return jsonify({'success': False, 'message': 'Token不能为空'}), 401
    
    payload = verify_token(token)
    if not payload:
        return jsonify({'success': False, 'message': 'Token无效或已过期'}), 401
    
    # 查询用户
    user = User.query.get(payload['user_id'])
    if not user or not user.status:
        return jsonify({'success': False, 'message': '用户不存在或已被禁用'}), 403
    
    return jsonify({
        'success': True,
        'data': {
            'user_id': payload['user_id'],
            'username': payload['username'],
            'user': user.to_dict()
        }
    })

@app.route('/api/register', methods=['POST'])
def register():
    """用户注册"""
    data = request.get_json()
    username = data.get('username')
    password = data.get('password')
    email = data.get('email')
    
    if not username or not password:
        return jsonify({'success': False, 'message': '用户名和密码不能为空'}), 400
    
    # 检查用户是否已存在
    if User.query.filter_by(username=username).first():
        return jsonify({'success': False, 'message': '用户名已存在'}), 409
    
    # 创建新用户（统一使用 bcrypt，与 verify_password 保持一致）
    password_hash = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
    new_user = User(
        username=username,
        password_hash=password_hash,
        email=email,
        role='test_engineer',
        status=True
    )
    
    db.session.add(new_user)
    db.session.commit()
    
    return jsonify({
        'success': True,
        'message': '注册成功',
        'data': new_user.to_dict()
    })


@app.route('/api/users', methods=['POST'])
def create_user_for_platform():
    """
    子平台创建用户时调用此接口（先在 Portal 创建认证账号，防止跨平台重名）
    请求体: { "username", "password", "role" }
    返回: { "success": true/false, "user_id": int }
    """
    data = request.get_json() or {}
    username = data.get('username', '').strip()
    password = data.get('password', '')
    role = data.get('role', 'test_engineer').strip()

    if not username or not password:
        return jsonify({'success': False, 'message': '用户名和密码不能为空'}), 400

    if len(password) < 8:
        return jsonify({'success': False, 'message': '密码至少8位'}), 400

    # 全局唯一性检查
    if User.query.filter_by(username=username).first():
        return jsonify({'success': False, 'message': '用户名已被注册'}), 409

    # 统一使用 bcrypt 哈希
    password_hash = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
    new_user = User(
        username=username,
        password_hash=password_hash,
        role=role,
        status=True
    )
    db.session.add(new_user)
    db.session.commit()

    return jsonify({
        'success': True,
        'message': '用户创建成功',
        'data': {'user_id': new_user.id, 'username': new_user.username}
    })

@app.route('/api/users', methods=['GET'])
def get_users():
    """获取用户列表（管理员功能）"""
    users = User.query.all()
    return jsonify({
        'success': True,
        'data': [user.to_dict() for user in users]
    })

@app.route('/api/users/<username>', methods=['DELETE'])
def delete_user_from_portal(username):
    """
    子平台删除用户时同步删除 Portal 认证账号
    """
    user = User.query.filter_by(username=username).first()
    if not user:
        return jsonify({'success': False, 'message': '用户不存在'}), 404

    db.session.delete(user)
    db.session.commit()
    return jsonify({'success': True, 'message': '用户已删除'})


# ========================
# 服务启停管理
# ========================

def _get_platform_status(platform):
    """获取指定平台所有容器的运行状态"""
    if not _docker_available:
        return {'error': 'Docker 不可用，请检查 docker.sock 挂载'}
    containers = PLATFORM_CONTAINERS.get(platform, [])
    if not containers:
        return {'error': f'未知平台: {platform}'}
    result = {
        'platform': platform,
        'running': 0,
        'stopped': 0,
        'containers': {}
    }
    for name in containers:
        try:
            c = _docker_client.containers.get(name)
            status = c.status
        except Exception:
            status = 'not_found'
        result['containers'][name] = status
        if status == 'running':
            result['running'] += 1
        else:
            result['stopped'] += 1
    result['all_running'] = result['running'] == len(containers)
    return result


@app.route('/api/service/status', methods=['GET'])
def service_status():
    """获取所有平台的服务状态"""
    if not _docker_available:
        return jsonify({'success': False, 'message': 'Docker 不可用'}), 503
    result = {}
    for platform in PLATFORM_CONTAINERS:
        result[platform] = _get_platform_status(platform)
    return jsonify({'success': True, 'data': result})


@app.route('/api/service/<platform>/start', methods=['POST'])
def service_start(platform):
    """启动指定平台的所有容器"""
    if not _docker_available:
        return jsonify({'success': False, 'message': 'Docker 不可用'}), 503
    containers = PLATFORM_CONTAINERS.get(platform, [])
    if not containers:
        return jsonify({'success': False, 'message': f'未知平台: {platform}'}), 404
    started = []
    failed = []
    for name in containers:
        try:
            c = _docker_client.containers.get(name)
            if c.status != 'running':
                c.start()
            started.append(name)
        except Exception as e:
            failed.append({'name': name, 'error': str(e)})
    return jsonify({
        'success': len(failed) == 0,
        'message': f'{platform}: 启动 {len(started)} 个容器' + (f'，{len(failed)} 个失败' if failed else ''),
        'data': {'started': started, 'failed': failed, 'status': _get_platform_status(platform)}
    })


@app.route('/api/service/<platform>/stop', methods=['POST'])
def service_stop(platform):
    """停止指定平台的所有容器"""
    if not _docker_available:
        return jsonify({'success': False, 'message': 'Docker 不可用'}), 503
    containers = PLATFORM_CONTAINERS.get(platform, [])
    if not containers:
        return jsonify({'success': False, 'message': f'未知平台: {platform}'}), 404
    stopped = []
    failed = []
    for name in containers:
        try:
            c = _docker_client.containers.get(name)
            if c.status == 'running':
                c.stop()
            stopped.append(name)
        except Exception as e:
            failed.append({'name': name, 'error': str(e)})
    return jsonify({
        'success': len(failed) == 0,
        'message': f'{platform}: 停止 {len(stopped)} 个容器' + (f'，{len(failed)} 个失败' if failed else ''),
        'data': {'stopped': stopped, 'failed': failed, 'status': _get_platform_status(platform)}
    })


if __name__ == '__main__':
    with app.app_context():
        db.create_all()
        print("[INFO] Database tables created!")
    
    app.run(host='0.0.0.0', port=5003, debug=False)

