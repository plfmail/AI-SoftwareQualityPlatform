from models import db, init_db
from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
from flask_socketio import SocketIO, emit
import os
import sys
from datetime import datetime

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from api.script import script_bp
from api.playwright import playwright_bp
from api.report import report_bp
from api.data import data_bp
from api.analyze import analyze_bp
from api.health import health_bp
from api.config import config_bp
from api.pytest import pytest_bp
from api.dashboard import dashboard_bp
from api.prompt import prompt_bp
from api.auth import auth_bp, init_default_admin, init_jwt_secret, _init_default_roles
from api.user import user_bp
from api.chat import chat_bp
from api.log import log_bp
from api.sonarqube import sonarqube_bp
from config import Config

app = Flask(__name__, static_folder='../frontend/dist', static_url_path='')
app.config.from_object(Config)
db.init_app(app)

CORS(app, resources={r'/api/*': {'origins': '*'}})
socketio = SocketIO(app, cors_allowed_origins='*', async_mode='threading')

app.register_blueprint(script_bp, url_prefix='/api/script')
app.register_blueprint(report_bp, url_prefix='/api/report')
app.register_blueprint(data_bp, url_prefix='/api/data')
app.register_blueprint(analyze_bp, url_prefix='/api/analyze')
app.register_blueprint(health_bp)
app.register_blueprint(config_bp, url_prefix='/api/config')
app.register_blueprint(pytest_bp, url_prefix='/api/pytest')
app.register_blueprint(playwright_bp, url_prefix='/api/playwright')
app.register_blueprint(dashboard_bp, url_prefix='/api/dashboard')
app.register_blueprint(prompt_bp, url_prefix='/api/prompt')
app.register_blueprint(auth_bp, url_prefix='/api/auth')
app.register_blueprint(user_bp, url_prefix='/api/user')
app.register_blueprint(chat_bp, url_prefix='/api/chat')
app.register_blueprint(log_bp, url_prefix='/api/log')
app.register_blueprint(sonarqube_bp, url_prefix='/api/sonarqube')

test_status_store = {}

def update_test_status(test_id, status, progress=None, message=None, result=None):
    if test_id not in test_status_store:
        test_status_store[test_id] = {}
    test_status_store[test_id].update({
        'status': status, 'progress': progress,
        'message': message, 'result': result,
        'updated_at': datetime.now().isoformat()
    })
    socketio.emit('test_status_update', {
        'test_id': test_id, 'status': status,
        'progress': progress, 'message': message, 'result': result
    }, namespace='/test')

@app.route('/')
def serve_index():
    return send_from_directory(app.static_folder, 'index.html')

@app.route('/assets/<path:filename>')
def serve_assets(filename):
    return send_from_directory(os.path.join(app.static_folder, 'assets'), filename)

@app.route('/api/health', methods=['GET'])
def health_check():
    return jsonify({'status': 'ok', 'timestamp': datetime.now().isoformat()})

@app.route('/api/status/<test_id>', methods=['GET'])
def get_status(test_id):
    return jsonify(test_status_store.get(test_id, {'status': 'unknown'}))

@socketio.on('connect', namespace='/test')
def handle_connect():
    emit('connected', {'data': 'Connected to test monitor'})

@socketio.on('subscribe', namespace='/test')
def handle_subscribe(data):
    test_id = data.get('test_id')
    if test_id and test_id in test_status_store:
        emit('test_status_update', test_status_store[test_id])

Config.init_app(app)

# 初始化 JWT 密钥（必须先于 init_default_admin）
with app.app_context():
    init_jwt_secret()
    init_default_admin()
    db.create_all()  # 创建缺失的数据库表
    _init_default_roles()  # 补数据，防止 roles 表为空

    # 启动时清理上次残留的 running 任务（用任务模型而非脚本模型）
    from models import PlaywrightTask, PytestTask
    cleaned = 0
    for model in [PlaywrightTask, PytestTask]:
        stuck = model.query.filter(model.status.in_(model.ACTIVE_STATUSES)).all()
        for t in stuck:
            t.status = 'stalled'
            db.session.add(t)
            cleaned += 1
    db.session.commit()
    print(f"[INFO] 已清理 {cleaned} 个残留执行任务")

# 定时清理线程（每20小时检查一次超时任务）
import threading
def _stalled_cleanup_loop():
    with app.app_context():
        while True:
            import time
            time.sleep(72000)  # 20小时 = 72000秒
            try:
                from models import PlaywrightTask, PytestTask
                for model in [PlaywrightTask, PytestTask]:
                    stuck = model.query.filter(model.status.in_(model.ACTIVE_STATUSES)).all()
                    for t in stuck:
                        t.status = 'stalled'
                        db.session.add(t)
                db.session.commit()
                print(f"[INFO] 定时清理完成")
            except Exception as e:
                print(f"[WARN] 定时清理异常: {e}")

threading.Thread(target=_stalled_cleanup_loop, daemon=True).start()

if __name__ == '__main__':
    socketio.run(app, host='0.0.0.0', port=5000, debug=False, allow_unsafe_werkzeug=True)