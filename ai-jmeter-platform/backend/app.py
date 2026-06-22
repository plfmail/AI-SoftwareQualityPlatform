from models import db, init_db
from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
from flask_socketio import SocketIO, emit
import os
import sys
import atexit
import signal
import logging
from logging.handlers import RotatingFileHandler
from datetime import datetime

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from api.script import script_bp
from api.execute import execute_bp
from api.report import report_bp
from api.data import data_bp
from api.analyze import analyze_bp
from api.health import health_bp
from api.config import config_bp
from api.nmap import nmap_bp
from api.dashboard import dashboard_bp
from api.prompt import prompt_bp
from api.auth import auth_bp, init_default_admin, init_jwt_secret
from api.user import user_bp
from api.chat import chat_bp
from api.log import log_bp
from config import Config

app = Flask(__name__, static_folder='../frontend/dist', static_url_path='')
app.config.from_object(Config)
db.init_app(app)

# 配置 AI 响应日志（方便调试多 XML 块场景）
_log_dir = os.path.join(os.path.dirname(__file__), 'logs')
os.makedirs(_log_dir, exist_ok=True)
ai_log_handler = RotatingFileHandler(
    os.path.join(_log_dir, 'ai_response.log'),
    maxBytes=10*1024*1024, backupCount=5, encoding='utf-8')
ai_log_handler.setLevel(logging.DEBUG)
ai_log_handler.setFormatter(logging.Formatter(
    '%(asctime)s [%(levelname)s] %(message)s'))
ai_logger = logging.getLogger('ai_response')
ai_logger.addHandler(ai_log_handler)
ai_logger.setLevel(logging.DEBUG)
ai_logger.propagate = False  # 不向上传播，避免重复

CORS(app, resources={r'/api/*': {'origins': '*'}})
socketio = SocketIO(app, cors_allowed_origins='*', async_mode='threading')

app.register_blueprint(script_bp, url_prefix='/api/script')
app.register_blueprint(execute_bp, url_prefix='/api/execute')
app.register_blueprint(report_bp, url_prefix='/api/report')
app.register_blueprint(data_bp, url_prefix='/api/data')
app.register_blueprint(analyze_bp, url_prefix='/api/analyze')
app.register_blueprint(health_bp)
app.register_blueprint(config_bp, url_prefix='/api/config')
app.register_blueprint(nmap_bp, url_prefix='/api/nmap')
app.register_blueprint(dashboard_bp, url_prefix='/api/dashboard')
app.register_blueprint(prompt_bp, url_prefix='/api/prompt')
app.register_blueprint(auth_bp, url_prefix='/api/auth')
app.register_blueprint(user_bp, url_prefix='/api/user')
app.register_blueprint(chat_bp, url_prefix='/api/chat')
app.register_blueprint(log_bp, url_prefix='/api/log')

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
    """旧版兼容端点：从 DB 读取测试状态（新版请使用 /api/execute/status/<test_id>）"""
    from models import TestTask
    task = TestTask.query.filter_by(task_id=test_id).first()
    if task:
        return jsonify({
            'test_id': task.task_id,
            'test_name': task.task_name,
            'status': task.status,
            'progress': task.progress,
            'message': task.message
        })
    return jsonify({'status': 'unknown'})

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

    # 启动时清理上次残留的 running 任务
    from models import TestTask, InvalidStateTransitionError
    try:
        stuck = TestTask.query.filter(TestTask.status.in_(TestTask.ACTIVE_STATUSES)).all()
        for s in stuck:
            try:
                s.transition_to('stalled', message='服务重启，任务中断', commit=False)
            except InvalidStateTransitionError:
                s.status = 'stalled'
                s.message = '服务重启，任务中断'
            db.session.add(s)
        db.session.commit()
        print(f"[INFO] 已清理 {len(stuck)} 个残留 JMeter 任务")
    except Exception as e:
        print(f"[WARN] 清理残留任务失败 (DB 可能未就绪): {e}")

# 定时清理线程（每30分钟检查一次超时任务，缩短自20小时）
import threading

# 全局 JMeter 清理标记，供信号处理使用
_jmeter_cleanup_stop = threading.Event()

def _kill_orphan_jmeter_processes():
    """强制终止所有可能的 JMeter 孤儿进程"""
    import subprocess as _sp
    try:
        # Windows: 按进程名终止 java 进程中的 JMeter（容错，失败不影响退出流程）
        _sp.run(['taskkill', '/F', '/FI', 'IMAGENAME eq java.exe', '/FI', 'WINDOWTITLE eq *jmeter*'],
                capture_output=True, timeout=10)
    except Exception:
        pass

def _on_process_exit():
    """进程退出时的清理钩子（atexit + signal）"""
    _jmeter_cleanup_stop.set()
    print("[INFO] 进程退出，执行清理...")
    _kill_orphan_jmeter_processes()
    # 标记所有运行中任务为 stalled
    try:
        with app.app_context():
            from models import TestTask, InvalidStateTransitionError
            stuck = TestTask.query.filter(
                TestTask.status.in_(TestTask.ACTIVE_STATUSES)
            ).all()
            for s in stuck:
                try:
                    s.transition_to('stalled', message='服务进程退出，任务中断', commit=False)
                except InvalidStateTransitionError:
                    s.status = 'stalled'
                    s.message = '服务进程退出，任务中断'
                db.session.add(s)
            db.session.commit()
            print(f"[INFO] 已清理 {len(stuck)} 个运行中任务")
    except Exception as e:
        print(f"[WARN] 退出清理失败: {e}")

atexit.register(_on_process_exit)
try:
    signal.signal(signal.SIGTERM, lambda signum, frame: _on_process_exit())
except (AttributeError, ValueError):
    # Windows 不支持 SIGTERM，仅依赖 atexit
    pass

def _jmeter_cleanup_loop():
    with app.app_context():
        while not _jmeter_cleanup_stop.is_set():
            import time
            time.sleep(1800)  # 30分钟，20h → 0.5h
            if _jmeter_cleanup_stop.is_set():
                break
            try:
                from models import TestTask, InvalidStateTransitionError
                stuck = TestTask.query.filter(TestTask.status.in_(TestTask.ACTIVE_STATUSES)).all()
                for s in stuck:
                    # 仅清理心跳超过 10 分钟未更新的任务（真实超时）
                    if s.last_heartbeat is None or (datetime.now() - s.last_heartbeat).total_seconds() > 600:
                        try:
                            s.transition_to('stalled', message='任务超时，自动标记为挂起', commit=False)
                        except InvalidStateTransitionError:
                            s.status = 'stalled'
                            s.message = '任务超时，自动标记为挂起'
                        db.session.add(s)
                db.session.commit()
                print(f"[INFO] JMeter 定时清理完成")
            except Exception as e:
                print(f"[WARN] JMeter 定时清理异常: {e}")

threading.Thread(target=_jmeter_cleanup_loop, daemon=True).start()

if __name__ == '__main__':
    socketio.run(app, host='0.0.0.0', port=5000, debug=False, allow_unsafe_werkzeug=True)