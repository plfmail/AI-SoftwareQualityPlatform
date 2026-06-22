"""
LifengTest 统一认证门户 - Flask后端
基于 AI 质量平台 Portal，适配 LifengTest 单平台场景。
提供登录 API、用户认证、Token 签发。
"""
from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime, timedelta
import jwt
import bcrypt
import os

app = Flask(__name__)
CORS(app)

app.config['SECRET_KEY'] = os.environ.get('SHARED_JWT_SECRET') or os.environ.get('SECRET_KEY', 'ai-platform-sso-secret-2026-v1')
app.config['SQLALCHEMY_DATABASE_URI'] = os.environ.get('DATABASE_URL', 'mysql+pymysql://root:root123456@127.0.0.1:3306/auth?charset=utf8mb4')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['TOKEN_EXPIRE_HOURS'] = 24

db = SQLAlchemy(app)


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
            'status': self.status,
        }


def verify_password(password_hash, password):
    try:
        return bcrypt.checkpw(password.encode('utf-8'), password_hash.encode('utf-8'))
    except Exception:
        return False


def generate_token(user):
    """签发 JWT，payload 包含完整用户信息供 LifengTest SSO 使用"""
    payload = {
        'user_id': user.id,
        'username': user.username,
        'email': user.email or '',
        'phone': user.phone or '',
        'department': user.department or '',
        'role': user.role or 'test_engineer',
        'is_active': user.status,
        'exp': datetime.utcnow() + timedelta(hours=app.config['TOKEN_EXPIRE_HOURS']),
        'iat': datetime.utcnow(),
    }
    return jwt.encode(payload, app.config['SECRET_KEY'], algorithm='HS256')


def verify_token(token):
    try:
        return jwt.decode(token, app.config['SECRET_KEY'], algorithms=['HS256'])
    except (jwt.ExpiredSignatureError, jwt.InvalidTokenError):
        return None


# --- 静态页面 ---
@app.route('/')
def serve_portal():
    return send_from_directory(os.path.join(os.path.dirname(__file__), 'static'), 'index.html')


@app.route('/src/i18n/<path:filename>')
def serve_i18n(filename):
    return send_from_directory(os.path.join(os.path.dirname(__file__), 'static', 'src', 'i18n'), filename)


# --- API ---
@app.route('/api/health', methods=['GET'])
def health_check():
    return jsonify({'status': 'ok', 'service': 'lifengtest-portal'})


@app.route('/api/login', methods=['POST'])
def login():
    data = request.get_json()
    username = data.get('username', '').strip()
    password = data.get('password', '')

    if not username or not password:
        return jsonify({'success': False, 'message': '用户名和密码不能为空'}), 400

    user = User.query.filter_by(username=username).first()
    if not user:
        return jsonify({'success': False, 'message': '用户名或密码错误'}), 401
    if not user.status:
        return jsonify({'success': False, 'message': '账号已被禁用'}), 403
    if not verify_password(user.password_hash, password):
        return jsonify({'success': False, 'message': '用户名或密码错误'}), 401

    user.last_login_at = datetime.now()
    user.last_login_ip = request.remote_addr
    db.session.commit()

    token = generate_token(user)
    return jsonify({
        'success': True,
        'message': '登录成功',
        'data': {'token': token, 'user': user.to_dict()},
    })


@app.route('/api/verify', methods=['POST'])
def verify():
    data = request.get_json()
    token = data.get('token')
    if not token:
        return jsonify({'success': False, 'message': 'Token不能为空'}), 400

    payload = verify_token(token)
    if not payload:
        return jsonify({'success': False, 'message': 'Token无效或已过期'}), 401

    user = User.query.get(payload['user_id'])
    if not user or not user.status:
        return jsonify({'success': False, 'message': '用户不存在或已被禁用'}), 403

    return jsonify({
        'success': True,
        'data': {'user_id': payload['user_id'], 'username': payload['username'], 'user': user.to_dict()},
    })


@app.route('/api/register', methods=['POST'])
def register():
    data = request.get_json()
    username = data.get('username', '').strip()
    password = data.get('password', '')
    email = data.get('email', '')

    if not username or not password:
        return jsonify({'success': False, 'message': '用户名和密码不能为空'}), 400
    if User.query.filter_by(username=username).first():
        return jsonify({'success': False, 'message': '用户名已存在'}), 409

    password_hash = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
    new_user = User(username=username, password_hash=password_hash, email=email, role='test_engineer', status=True)
    db.session.add(new_user)
    db.session.commit()

    return jsonify({'success': True, 'message': '注册成功', 'data': new_user.to_dict()})


@app.route('/api/users', methods=['POST'])
def create_user():
    data = request.get_json() or {}
    username = data.get('username', '').strip()
    password = data.get('password', '')
    role = data.get('role', 'test_engineer').strip()
    if not username or not password:
        return jsonify({'success': False, 'message': '用户名和密码不能为空'}), 400
    if len(password) < 8:
        return jsonify({'success': False, 'message': '密码至少8位'}), 400
    if User.query.filter_by(username=username).first():
        return jsonify({'success': False, 'message': '用户名已被注册'}), 409

    password_hash = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
    new_user = User(username=username, password_hash=password_hash, role=role, status=True)
    db.session.add(new_user)
    db.session.commit()

    return jsonify({'success': True, 'message': '用户创建成功', 'data': {'user_id': new_user.id, 'username': new_user.username}})


@app.route('/api/users', methods=['GET'])
def get_users():
    users = User.query.all()
    return jsonify({'success': True, 'data': [u.to_dict() for u in users]})


if __name__ == '__main__':
    with app.app_context():
        db.create_all()
        print("[INFO] Database tables created!")
    app.run(host='0.0.0.0', port=5003, debug=False)
