from flask import Blueprint, request, jsonify, current_app, copy_current_request_context, g
import os
import sys
import uuid
import subprocess
import threading
import time as time_module
import requests as _requests
import threading
import time
from datetime import datetime, date
import xml.etree.ElementTree as ET

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services.ai_service import AIService
from services.report_service import ReportService
from config import Config
from models import (
    db, TestTask, TestReport, PerformanceMetric, User, AiResponseLog,
    TestSuite, SuiteScript,
    InvalidStateTransitionError,
)
from api.auth import login_required

execute_bp = Blueprint('execute', __name__)
report_service = ReportService()

def _get_user_id():
    try:
        return g.current_user.id if g.current_user else None
    except Exception:
        return None

# ── 运行时对象缓存（仅存进程引用、停止信号等，状态以 DB 为权威源）──
_test_tasks = {}  # {test_id: {_process, _stop_event, _ai_session, _ai_cancelled, _app, _log_id, files}}
_test_tasks_lock = threading.Lock()
_MAX_TEST_TASKS = 100

def _cleanup_old_tasks():
    """终态任务内存回收（仅清理运行时对象，不影响 DB 状态）"""
    with _test_tasks_lock:
        if len(_test_tasks) > _MAX_TEST_TASKS:
            terminal_keys = [k for k, v in _test_tasks.items()
                           if v.get('_status') in ('completed', 'failed', 'stopped')]
            for k in terminal_keys[:len(_test_tasks) - _MAX_TEST_TASKS + 10]:
                _test_tasks.pop(k, None)

# ── 计数器（DB 权威读取，内存缓存减少查询）──
_counter_lock = threading.Lock()
_counter_cache = {}  # { test_name: { 'date': 'YYYYMMDD', 'counter': int } }

def _get_test_counter(test_name):
    """从 DB run_counter 字段读取当日最大序号+1，替代文件名解析"""
    today = date.today()
    with _counter_lock:
        cached = _counter_cache.get(test_name)
        if cached and cached['date'] == today.strftime('%Y%m%d'):
            cached['counter'] += 1
            return cached['counter']
    try:
        max_val = db.session.query(db.func.max(TestTask.run_counter)).filter(
            TestTask.task_name == test_name,
            TestTask.start_time >= datetime.combine(today, datetime.min.time())
        ).scalar()
        counter = (max_val or 0) + 1
    except Exception as e:
        print(f"[WARN] Counter DB fallback: {e}")
        try:
            db.session.rollback()
        except Exception:
            pass
        counter = 1
    with _counter_lock:
        _counter_cache[test_name] = {'date': today.strftime('%Y%m%d'), 'counter': counter}
    return counter


# ═══════════════════════════════════════════════════════════
# 新增：状态更新核心 — DB 权威 + 状态守卫
# ═══════════════════════════════════════════════════════════
def _push_socketio(test_id, status, progress, message, result=None):
    """推送 SocketIO 实时状态事件"""
    try:
        from app import socketio
        with _test_tasks_lock:
            task = _test_tasks.get(test_id, {})
        socketio.emit('test_status_update', {
            'test_id': test_id,
            'status': status,
            'progress': progress,
            'message': message,
            'result': result,
            'files': task.get('files', {})
        }, namespace='/test')
    except Exception:
        pass


def _sync_ai_response_log(test_id, status, message=None):
    """同步 AiResponseLog 终态"""
    with _test_tasks_lock:
        log_id = _test_tasks.get(test_id, {}).get('_log_id')
    if not log_id:
        return
    try:
        log_entry = db.session.get(AiResponseLog, log_id)
        if log_entry:
            log_entry.status = 'success' if status == 'completed' else status
            if status in ('failed', 'stopped'):
                log_entry.error_message = message
            db.session.commit()
    except Exception as e:
        print(f"[WARN] AiResponseLog sync failed: {e}")
        try:
            db.session.rollback()
        except Exception:
            pass


def _update_task_status(app_ctx, test_id, status, progress=None, message=None,
                        error_message=None, result=None):
    """以 DB 为权威源更新 TestTask 状态。

    1. DB transition_to() — 带 InvalidStateTransitionError 守卫
    2. 同步内存缓存 _test_tasks（SocketIO 读取用）
    3. 推送 SocketIO 实时事件
    4. 终态同步 AiResponseLog
    """
    # 1. DB 权威更新
    with app_ctx.app_context():
        task = TestTask.query.filter_by(task_id=test_id).first()
        if not task:
            return
        try:
            task.transition_to(
                status, progress=progress, message=message,
                error_message=error_message, commit=True
            )
        except InvalidStateTransitionError as e:
            print(f"[WARN] State transition blocked: {e}")
            return

    # 2. 同步内存缓存
    with _test_tasks_lock:
        if test_id in _test_tasks:
            _test_tasks[test_id].update({
                '_status': status,
                '_progress': progress if progress is not None else 0,
                '_message': message or '',
            })

    # 3. SocketIO 推送
    _push_socketio(test_id, status, progress or 0, message, result)

    # 4. 终态回收 + AiResponseLog 同步
    if status in TestTask.TERMINAL_STATUSES:
        with app_ctx.app_context():
            _sync_ai_response_log(test_id, status, message)
        _cleanup_old_tasks()


# ═══════════════════════════════════════════════════════════
# /start — 创建并启动测试任务
# ═══════════════════════════════════════════════════════════
@execute_bp.route('/start', methods=['POST'])
@login_required
def start_test():
    try:
        data = request.get_json()
        script_id = data.get('script_id')
        test_name = data.get('test_name', f"test_{datetime.now().strftime('%Y%m%d_%H%M%S')}")

        if not script_id:
            return jsonify({'success': False, 'error': '请提供脚本ID'}), 400

        # 重名检查：使用 TestTask.ACTIVE_STATUSES（含 stalled）
        dup = TestTask.query.filter(
            TestTask.script_id == script_id,
            TestTask.task_name == test_name,
            TestTask.status.in_(TestTask.ACTIVE_STATUSES)
        ).first()
        if dup:
            return jsonify({'success': False, 'error': f'同名测试任务已在执行中: {test_name}'}), 409

        # 查找脚本文件
        script_file = None
        suffix = f"_{script_id}.jmx"
        for filename in os.listdir(Config.SCRIPT_DIR):
            if filename.endswith(suffix):
                script_file = os.path.join(Config.SCRIPT_DIR, filename)
                break
        if not script_file or not os.path.exists(script_file):
            return jsonify({'success': False, 'error': '脚本不存在'}), 404

        jmeter_path = Config.get_jmeter_path()
        if not os.path.exists(jmeter_path):
            return jsonify({
                'success': False,
                'error': f'JMeter 可执行文件未找到: {jmeter_path}。请在设置中配置正确的路径。'
            }), 400

        test_id = str(uuid.uuid4())
        date_str = date.today().strftime('%Y%m%d')
        counter = _get_test_counter(test_name)
        JMETER_TIMEOUT = int(os.environ.get('JMETER_TIMEOUT', '600'))
        report_name = f"{test_name}{date_str}_{counter}_report.html"
        log_file = os.path.join(Config.LOG_DIR, f"{test_name}{date_str}_{counter}_result.csv")
        xml_output = os.path.join(Config.LOG_DIR, f"{test_name}{date_str}_{counter}_metrics.xml")
        report_html = os.path.join(Config.REPORT_DIR, report_name)

        # 初始化运行时对象缓存
        with _test_tasks_lock:
            _test_tasks[test_id] = {
                '_status': 'pending',
                '_progress': 0,
                'test_name': test_name,
                'script_id': script_id,
                'created_at': datetime.now().isoformat(),
                'created_by': _get_user_id(),
                'files': {
                    'script': script_file,
                    'log': log_file,
                    'xml': xml_output,
                    'report': report_html,
                    'report_filename': report_name
                }
            }

        # DB 持久化
        try:
            task_record = TestTask(
                task_id=test_id,
                task_name=test_name,
                script_id=script_id,
                script_name=os.path.basename(script_file),
                status='pending',
                progress=0,
                message='准备执行测试...',
                log_file_path=log_file,
                csv_file_path=log_file,
                xml_file_path=xml_output,
                report_file_path=report_html,
                start_time=datetime.now(),
                run_counter=counter,
                created_by=_get_user_id()
            )
            db.session.add(task_record)
            db.session.commit()
        except Exception as e:
            print(f"[ERROR] Failed to persist TestTask: {e}")
            db.session.rollback()
            with _test_tasks_lock:
                _test_tasks.pop(test_id, None)
            return jsonify({'success': False, 'error': f'任务创建失败: {str(e)}'}), 500

        # AiResponseLog
        _log_id = None
        try:
            _log_entry = AiResponseLog(
                platform='jmeter',
                req_type='execute',
                req_id=test_id,
                req_prompt=f'执行脚本: {script_file}',
                model=None,
                duration_ms=None,
                created_by=g.current_user.username if _get_user_id() else None,
                template_name=None,
                script_name=os.path.basename(script_file),
                status='running'
            )
            db.session.add(_log_entry)
            db.session.commit()
            _log_id = _log_entry.id
        except Exception as ex:
            db.session.rollback()
            print(f"[WARN] AiResponseLog write failed: {ex}")

        if _log_id:
            with _test_tasks_lock:
                _test_tasks[test_id]['_log_id'] = _log_id

        flask_app = current_app._get_current_object()
        thread = threading.Thread(
            target=_execute_test_pipeline,
            args=(flask_app, test_id, jmeter_path, script_file, log_file, xml_output, report_html)
        )
        thread.daemon = True
        thread.start()

        return jsonify({
            'success': True,
            'test_id': test_id,
            'test_name': test_name,
            'status': 'pending',
            'message': '测试任务已创建，正在启动...'
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@execute_bp.route('/status/<test_id>', methods=['GET'])
def get_test_status(test_id):
    """获取测试状态（内存缓存 + DB 兜底）"""
    with _test_tasks_lock:
        if test_id in _test_tasks:
            t = _test_tasks[test_id]
            task_data = {
                'test_id': test_id,
                'test_name': t.get('test_name', ''),
                'script_id': t.get('script_id', ''),
                'status': t.get('_status', 'pending'),
                'progress': t.get('_progress', 0),
                'message': t.get('_message', ''),
                'created_at': t.get('created_at'),
                'files': t.get('files', {})
            }
            return jsonify({'success': True, 'data': task_data})
    task = TestTask.query.filter_by(task_id=test_id).first()
    if task:
        data = {
            'test_id': task.task_id,
            'test_name': task.task_name,
            'script_id': task.script_id,
            'status': task.status,
            'progress': task.progress,
            'message': task.message,
            'created_at': task.created_at.isoformat() if task.created_at else None,
            'files': {
                'log': task.log_file_path,
                'report': task.report_file_path,
                'report_filename': os.path.basename(task.report_file_path) if task.report_file_path else None
            }
        }
        return jsonify({'success': True, 'data': data})
    return jsonify({'success': False, 'error': '测试任务不存在'}), 404


@execute_bp.route('/list', methods=['GET'])
def list_tests():
    try:
        with _test_tasks_lock:
            mem_tests = []
            for k, t in _test_tasks.items():
                mem_tests.append({
                    'test_id': k,
                    'test_name': t.get('test_name', ''),
                    'script_id': t.get('script_id', ''),
                    'status': t.get('_status', 'pending'),
                    'progress': t.get('_progress', 0),
                    'message': t.get('_message', ''),
                    'created_at': t.get('created_at'),
                    'files': t.get('files', {})
                })
        db_tasks = TestTask.query.order_by(TestTask.created_at.desc()).limit(50).all()
        user_ids = {t.created_by for t in db_tasks if t.created_by}
        user_map = {}
        if user_ids:
            for u in User.query.filter(User.id.in_(list(user_ids))).all():
                user_map[u.id] = u.username
        db_tests = [{
            'test_id': t.task_id,
            'test_name': t.task_name,
            'script_id': t.script_id,
            'status': t.status,
            'progress': t.progress,
            'message': t.message,
            'created_at': t.created_at.isoformat() if t.created_at else None,
            'created_by': t.created_by or '-',
            'created_by_name': user_map.get(t.created_by, '-') if t.created_by else '-',
            'files': {
                'log': t.log_file_path,
                'report': t.report_file_path,
                'report_filename': os.path.basename(t.report_file_path) if t.report_file_path else None
            }
        } for t in db_tasks]
        seen_ids = {t['test_id'] for t in mem_tests}
        merged = mem_tests + [t for t in db_tests if t['test_id'] not in seen_ids]
        merged.sort(key=lambda x: x.get('created_at') or '', reverse=True)
        return jsonify({'success': True, 'tests': merged})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


# ═══════════════════════════════════════════════════════════
# /stop — 状态守卫 + 事务保护（Bug #1, #3, #5 修复）
# ═══════════════════════════════════════════════════════════
@execute_bp.route('/stop/<test_id>', methods=['POST'])
def stop_test(test_id):
    """停止测试任务：先校验状态合法性，再关 AI + 杀进程，最后 DB 写入"""

    # 1. 查询 DB，校验是否可停止
    task = TestTask.query.filter_by(task_id=test_id).first()
    if not task:
        return jsonify({'success': False, 'error': '测试任务不存在'}), 404

    if not task.can_stop():
        return jsonify({
            'success': False,
            'error': f'当前状态为 {task.status}，不允许停止'
        }), 400

    # 2. 读取运行时对象
    with _test_tasks_lock:
        rt = _test_tasks.get(test_id, {})

    # 3. 关闭 AI HTTP session（如果正在进行 AI 分析）
    ai_session = rt.get('_ai_session')
    if ai_session:
        try:
            ai_session.close()
        except Exception:
            pass

    # 4. 发送停止信号 + 杀 JMeter 子进程
    stop_event = rt.get('_stop_event')
    if stop_event:
        stop_event.set()

    process = rt.get('_process')
    if process and process.poll() is None:
        try:
            process.kill()
            process.wait(timeout=5)
        except Exception:
            pass

    # 5. 设置取消标志（AI 分析阶段检查此标志）
    with _test_tasks_lock:
        if test_id in _test_tasks:
            _test_tasks[test_id]['_ai_cancelled'] = True
            _test_tasks[test_id].pop('_ai_session', None)

    # 6. DB 写入（带事务保护）
    try:
        task.transition_to('stopped', progress=100, message='测试已手动停止', commit=False)
        task.end_time = datetime.now()
        if task.start_time:
            task.total_duration = int((task.end_time - task.start_time).total_seconds())
        db.session.commit()
    except InvalidStateTransitionError as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 409
    except Exception as e:
        db.session.rollback()
        print(f"[ERROR] Stop task DB write failed: {e}")
        return jsonify({'success': False, 'error': '数据库写入失败'}), 500

    # 7. 同步内存缓存
    with _test_tasks_lock:
        if test_id in _test_tasks:
            _test_tasks[test_id]['_status'] = 'stopped'

    # 8. 同步 AiResponseLog
    _sync_ai_response_log(test_id, 'stopped', '测试已手动停止')

    _cleanup_old_tasks()
    return jsonify({'success': True, 'message': '测试已停止'})


# ═══════════════════════════════════════════════════════════
# _execute_test_pipeline — 五阶段流水线（使用 transition_to 守卫）
# ═══════════════════════════════════════════════════════════
def _execute_test_pipeline(app, test_id, jmeter_path, script_file, log_file, xml_output, report_html):
    """执行完整的测试流水线（DB 权威 + 状态守卫）"""
    try:
        with _test_tasks_lock:
            _test_tasks[test_id]['_app'] = app

        # 阶段 1: 验证脚本
        _update_task_status(app, test_id, 'validating', progress=10, message='正在验证 JMeter 脚本...')
        time.sleep(1)

        # 阶段 2: 执行 JMeter 测试
        _update_task_status(app, test_id, 'running', progress=30, message='正在执行性能测试，请稍候...')

        command = [
            jmeter_path,
            '-n',
            '-t', script_file,
            '-l', log_file,
            '-j', os.path.join(Config.LOG_DIR, f"{test_id}_jmeter.log"),
            f"-GHEAP=-Xmx512m"
        ]

        try:
            process = subprocess.Popen(
                command,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True
            )
        except Exception as e:
            _update_task_status(app, test_id, 'failed', progress=100,
                                message=f'无法启动 JMeter 进程: {str(e)}')
            return

        # 保存运行时引用
        stop_event = threading.Event()
        heartbeat_stop = threading.Event()
        with _test_tasks_lock:
            _test_tasks[test_id]['_process'] = process
            _test_tasks[test_id]['_stop_event'] = stop_event

        # ── 心跳 worker（使用 TestTask.ACTIVE_STATUSES）──
        def heartbeat_worker():
            consecutive_failures = 0
            max_failures = 5
            while not heartbeat_stop.is_set():
                try:
                    with app.app_context():
                        t = TestTask.query.filter_by(task_id=test_id).first()
                        if t and t.status in TestTask.ACTIVE_STATUSES:
                            t.last_heartbeat = datetime.now()
                            db.session.commit()
                        elif t and t.status in TestTask.TERMINAL_STATUSES:
                            break
                    consecutive_failures = 0
                except Exception as e:
                    consecutive_failures += 1
                    print(f"[WARN] Heartbeat failed {consecutive_failures}/{max_failures}: {e}")
                    try:
                        db.session.rollback()
                    except Exception:
                        pass
                    if consecutive_failures >= max_failures:
                        print(f"[ERROR] Heartbeat lost for {test_id}")
                        try:
                            with app.app_context():
                                t = TestTask.query.filter_by(task_id=test_id).first()
                                if t and t.status == 'running':
                                    t.transition_to('stalled',
                                                    message='心跳失联，任务异常中断',
                                                    commit=True)
                        except InvalidStateTransitionError:
                            pass
                        except Exception as mark_err:
                            print(f"[ERROR] Stall mark failed: {mark_err}")
                        break
                    backoff = min(1 * (2 ** (consecutive_failures - 1)), 30)
                    heartbeat_stop.wait(backoff)
                    continue
                heartbeat_stop.wait(30)

        hb_thread = threading.Thread(target=heartbeat_worker, daemon=True)
        hb_thread.start()

        # ── 等待 JMeter 执行完成（带超时兜底）──
        try:
            elapsed = 0
            while process.poll() is None:
                time.sleep(2)
                elapsed += 2
                if stop_event.is_set():
                    process.kill()
                    process.wait(timeout=5)
                    heartbeat_stop.set()
                    _update_task_status(app, test_id, 'stopped', progress=100,
                                        message='测试已手动停止')
                    return
                if elapsed >= JMETER_TIMEOUT:
                    process.kill()
                    process.wait(timeout=5)
                    heartbeat_stop.set()
                    _update_task_status(app, test_id, 'failed', progress=100,
                                        message=f'JMeter 执行超时({JMETER_TIMEOUT}s)，已强制终止')
                    return
                # 进度递增
                current_progress = 30
                with _test_tasks_lock:
                    rt = _test_tasks.get(test_id)
                    if rt:
                        current_progress = rt.get('_progress', 30)
                if current_progress < 60:
                    _update_task_status(app, test_id, 'running',
                                        progress=current_progress + 5,
                                        message='测试执行中...')

            heartbeat_stop.set()
            stdout, stderr = process.communicate()

            if process.returncode != 0:
                error_lines = [line for line in (stderr or '').splitlines()
                               if not (line.strip().startswith('INFO:')
                                       or line.strip().startswith('WARN ')
                                       or 'FileSystemPreferences' in line)]
                error_msg = '\n'.join(error_lines) if error_lines else stderr
                _update_task_status(app, test_id, 'failed', progress=100,
                                    message=f'JMeter 执行失败(返回码{process.returncode}): {error_msg}')
                return

        except Exception as e:
            _update_task_status(app, test_id, 'failed', progress=100,
                                message=f'执行异常: {str(e)}')
            return
        finally:
            heartbeat_stop.set()
            try:
                if process.poll() is None:
                    process.kill()
                    process.wait(timeout=5)
            except Exception:
                pass

        # ── 检查是否被取消 ──
        with _test_tasks_lock:
            cancelled = _test_tasks.get(test_id, {}).get('_ai_cancelled')
        if cancelled:
            _update_task_status(app, test_id, 'stopped', progress=100,
                                message='测试已手动停止')
            return

        # 阶段 3: 提取指标
        _update_task_status(app, test_id, 'analyzing', progress=70,
                            message='正在分析测试结果...')

        if not os.path.exists(log_file):
            _update_task_status(app, test_id, 'failed', progress=100,
                                message='测试结果文件未生成')
            return

        try:
            analysis_result = _extract_metrics(log_file, xml_output)
        except Exception as e:
            _update_task_status(app, test_id, 'failed', progress=100,
                                message=f'指标提取失败: {str(e)}')
            return

        # 阶段 4: 生成 AI 分析报告
        with _test_tasks_lock:
            cancelled = _test_tasks.get(test_id, {}).get('_ai_cancelled')
        if cancelled:
            _update_task_status(app, test_id, 'stopped', progress=100,
                                message='测试已手动停止')
            return

        _update_task_status(app, test_id, 'reporting', progress=85,
                            message='正在生成 AI 分析报告...')

        try:
            ai_report = _generate_ai_report(analysis_result)
        except Exception as e:
            ai_report = f"AI 分析生成失败: {str(e)}"

        # 阶段 5: 生成 HTML 报告
        _update_task_status(app, test_id, 'reporting', progress=95,
                            message='正在生成 HTML 报告...')

        try:
            html_table = _convert_xml_to_html_table(xml_output)
            with _test_tasks_lock:
                _test_name = _test_tasks[test_id].get('test_name', 'test')
            report_service.generate_html_report(
                html_table, ai_report, report_html, test_name=_test_name
            )
        except Exception as e:
            _update_task_status(app, test_id, 'failed', progress=100,
                                message=f'报告生成失败: {str(e)}')
            return

        # 保存性能指标
        try:
            with app.app_context():
                _save_performance_metrics(test_id, analysis_result)
        except Exception as e:
            print(f"[EXECUTE] 保存性能指标失败: {e}")

        # 保存报告到 DB
        try:
            with app.app_context():
                report_id = str(uuid.uuid4())
                with _test_tasks_lock:
                    _task_name = _test_tasks[test_id].get('test_name', 'test')
                    _created_by = _test_tasks.get(test_id, {}).get('created_by')
                report_record = TestReport(
                    report_id=report_id,
                    task_id=test_id,
                    task_name=_task_name,
                    report_type='html',
                    file_name=os.path.basename(report_html),
                    file_path=report_html,
                    file_size=os.path.getsize(report_html),
                    ai_summary=ai_report[:500] if ai_report else '',
                    status='generated',
                    created_by=_created_by
                )
                db.session.add(report_record)
                db.session.commit()
        except Exception as e:
            print(f"[EXECUTE] 保存报告记录失败: {e}")

        result_data = {
            'metrics': analysis_result,
            'ai_report': ai_report,
            'files': {'csv': log_file, 'xml': xml_output, 'html': report_html}
        }
        _update_task_status(app, test_id, 'completed', progress=100,
                            message='测试完成！报告已生成。', result=result_data)

    except Exception as e:
        _update_task_status(app, test_id, 'failed', progress=100,
                            message=f'测试流水线异常: {str(e)}')


def _save_performance_metrics(test_id, metrics_data):
    if not metrics_data or not isinstance(metrics_data, list):
        return
    for item in metrics_data:
        if not isinstance(item, dict):
            continue
        metric = PerformanceMetric(
            task_id=test_id,
            label=item.get('name', ''),
            mean_time=item.get('mean'),
            median_time=item.get('median'),
            min_time=item.get('minimum'),
            max_time=item.get('maximum'),
            percentile_90=item.get('percentile90'),
            percentile_95=item.get('percentile95'),
            percentile_99=item.get('percentile99'),
            request_count=item.get('count'),
            error_rate=item.get('error')
        )
        db.session.add(metric)
    db.session.commit()


def _extract_metrics(csv_file, xml_output):
    import pandas as pd
    MAX_CSV_SIZE_MB = 5
    limit_bytes = MAX_CSV_SIZE_MB * 1024 * 1024
    lines = []
    current_size = 0
    with open(csv_file, 'r', encoding='utf-8-sig') as f:
        header = f.readline()
        lines.append(header)
        current_size += len(header.encode('utf-8'))
        for line in f:
            line_bytes = len(line.encode('utf-8'))
            if current_size + line_bytes > limit_bytes:
                break
            lines.append(line)
            current_size += line_bytes
    if current_size >= limit_bytes:
        print(f"[WARN] CSV 文件已截断至 {MAX_CSV_SIZE_MB}MB")
    import io
    df = pd.read_csv(io.StringIO(''.join(lines)))
    grouped_df = df.groupby('label').agg({
        'elapsed': ['mean', 'count'],
        'success': lambda x: (x == True).sum(),
    })
    grouped_df['error'] = (1 - grouped_df[('success', '<lambda>')] / grouped_df[('elapsed', 'count')]) * 100
    grouped_df = grouped_df[['elapsed', 'error']]
    grouped_df.columns = ['mean', 'count', 'error']
    grouped_df['median'] = df.groupby('label')['elapsed'].median()
    grouped_df['average'] = df.groupby('label')['elapsed'].mean()
    grouped_df['maximum'] = df.groupby('label')['elapsed'].max()
    grouped_df['minimum'] = df.groupby('label')['elapsed'].min()
    grouped_df['percentile90'] = df.groupby('label')['elapsed'].quantile(0.90)
    grouped_df['percentile95'] = df.groupby('label')['elapsed'].quantile(0.95)
    grouped_df['percentile99'] = df.groupby('label')['elapsed'].quantile(0.99)
    grouped_df.reset_index(inplace=True)
    grouped_df.rename(columns={'label': 'name'}, inplace=True)
    root = ET.Element('metrics')
    for _, row in grouped_df.iterrows():
        item = ET.SubElement(root, 'item', name=row['name'])
        for metric_name, metric_value in row.items():
            ET.SubElement(item, metric_name).text = str(metric_value)
    tree = ET.ElementTree(root)
    tree.write(xml_output)
    metrics_data = []
    for _, row in grouped_df.iterrows():
        metrics_data.append({
            'name': row['name'],
            'mean': round(row['mean'], 2),
            'count': int(row['count']),
            'error': round(row['error'], 2),
            'median': round(row['median'], 2),
            'average': round(row['average'], 2),
            'maximum': round(row['maximum'], 2),
            'minimum': round(row['minimum'], 2),
            'percentile90': round(row['percentile90'], 2),
            'percentile95': round(row['percentile95'], 2),
            'percentile99': round(row['percentile99'], 2)
        })
    return metrics_data


def _generate_ai_report(metrics_data):
    root = ET.Element('metrics')
    for item_data in metrics_data:
        item = ET.SubElement(root, 'item', name=item_data['name'])
        for key, value in item_data.items():
            if key != 'name':
                ET.SubElement(item, key).text = str(value)
    xml_str = ET.tostring(root, encoding='unicode')
    prompt = f"""{xml_str}\n\n请作为性能架构师，基于以上 JMeter 测试数据生成专业的性能分析报告。\n报告要求：\n1. 总体性能评估（响应时间、吞吐量、错误率）\n2. 瓶颈识别与分析\n3. 优化建议\n4. 风险点提示\n5. 结论与下一步行动建议\n\n请用中文输出，格式清晰专业。"""
    from services.ai_service import AIService
    service = AIService.create()
    return service.generate_text(prompt)


def _convert_xml_to_html_table(xml_file):
    tree = ET.parse(xml_file)
    root = tree.getroot()
    if len(root) == 0:
        return "<p>暂无数据</p>"
    headers = [child.tag for child in root[0]]
    html = '<table class="metrics-table"><thead><tr>'
    for header in headers:
        html += f'<th>{header}</th>'
    html += '</tr></thead><tbody>'
    for element in root:
        html += '<tr>'
        for child in element:
            html += f'<td>{child.text}</td>'
        html += '</tr>'
    html += '</tbody></table>'
    return html


# ═══════════════════════════════════════════════════════════
# 批量串行执行
# ═══════════════════════════════════════════════════════════
@execute_bp.route('/batch-execute', methods=['POST'])
@login_required
def batch_execute_jmeter():
    data = request.get_json() or {}
    script_ids = data.get('script_ids', [])
    name = data.get('name', f"批量执行_{datetime.now().strftime('%m%d %H:%M')}")
    if not script_ids or not isinstance(script_ids, list):
        return jsonify({'success': False, 'error': '请提供要执行的脚本ID列表'}), 400
    batch_id = f"jmeter_exec_{datetime.now().strftime('%H%M%S%f')}"
    flask_app = current_app._get_current_object()
    from models import BatchJob
    import json as _json
    job = BatchJob(
        id=batch_id, name=name, status='running', total=len(script_ids), current=0,
        scripts_json=_json.dumps(script_ids), results_json=_json.dumps([]),
        created_by=_get_user_id())
    db.session.add(job)
    db.session.commit()
    try:
        log_entry = AiResponseLog(
            platform='jmeter', req_type='batch_execute',
            req_id=batch_id, req_prompt=f'批量执行 {len(script_ids)} 个脚本',
            model=None, script_name=name, created_by=_get_user_id(), status='running'
        )
        db.session.add(log_entry)
        db.session.commit()
    except Exception as e:
        print(f'[WARN] AiResponseLog write failed: {e}')
    threading.Thread(target=_jmeter_run_batch_job, args=(batch_id, flask_app), daemon=True).start()
    return jsonify({'success': True, 'batch_id': batch_id, 'total': len(script_ids), 'name': name})


def _run_jmeter_single(script_id, test_name, flask_app, created_by=None):
    import os
    from config import Config
    from models import db, TestTask, InvalidStateTransitionError
    script_file = None
    suffix = f"_{script_id}.jmx"
    for filename in os.listdir(Config.SCRIPT_DIR):
        if filename.endswith(suffix):
            script_file = os.path.join(Config.SCRIPT_DIR, filename)
            break
    if not script_file or not os.path.exists(script_file):
        return {'script_id': script_id, 'status': 'failed', 'error': f'脚本不存在: {script_id}'}
    date_str = date.today().strftime('%Y%m%d')
    counter = _get_test_counter(test_name)
    log_file = os.path.join(Config.LOG_DIR, f"{test_name}{date_str}_{counter}_result.csv")
    xml_output = os.path.join(Config.LOG_DIR, f"{test_name}{date_str}_{counter}_metrics.xml")
    report_html = os.path.join(Config.REPORT_DIR, f"{test_name}{date_str}_{counter}_report.html")
    task_id = f"batch_{script_id[:8]}_{datetime.now().strftime('%H%M%S%f')}"
    try:
        task = TestTask(
            task_id=task_id, task_name=test_name, script_id=script_id,
            script_name=os.path.basename(script_file),
            status='pending', progress=0, message='准备执行...',
            log_file_path=log_file, csv_file_path=log_file,
            xml_file_path=xml_output, report_file_path=report_html,
            start_time=datetime.now(), created_by=created_by
        )
        db.session.add(task)
        db.session.commit()
    except Exception as e:
        print(f"[_run_jmeter_single] DB write error: {e}")
        db.session.rollback()
    _log_id = None
    try:
        log_entry = AiResponseLog(
            req_id=task_id, req_type='execute', req_prompt=f"JMeter execute: {test_name}",
            response='', model='jmeter', script_name=os.path.basename(script_file),
            status='running', created_by=created_by
        )
        db.session.add(log_entry)
        db.session.commit()
        _log_id = log_entry.id
    except Exception as e:
        print(f"[_run_jmeter_single] AiResponseLog write error: {e}")
        db.session.rollback()
    _update_task_status(flask_app, task_id, 'running', progress=0, message='批量执行中...')
    jmeter_path = Config.get_jmeter_path()
    if not os.path.exists(jmeter_path):
        result = {'script_id': script_id, 'status': 'failed', 'error': f'JMeter 未找到: {jmeter_path}'}
        _finish_single(task_id, 'failed', 100, f'JMeter 未找到', result, flask_app, log_id=_log_id)
        return result
    command = [jmeter_path, '-n', '-t', script_file, '-l', log_file,
               '-j', os.path.join(Config.LOG_DIR, f"{task_id}_jmeter.log")]
    try:
        proc = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        stdout, stderr = proc.communicate(timeout=600)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait()
        result = {'script_id': script_id, 'status': 'failed', 'error': 'JMeter 执行超时（10分钟）'}
        _finish_single(task_id, 'failed', 100, '执行超时', result, flask_app, log_id=_log_id)
        return result
    if proc.returncode != 0:
        result = {'script_id': script_id, 'status': 'failed', 'error': f'JMeter 返回码 {proc.returncode}'}
        _finish_single(task_id, 'failed', 100, f'执行失败({proc.returncode})', result, flask_app, log_id=_log_id)
        return result
    if not os.path.exists(log_file):
        result = {'script_id': script_id, 'status': 'failed', 'error': '结果 CSV 未生成'}
        _finish_single(task_id, 'failed', 100, '结果文件未生成', result, flask_app, log_id=_log_id)
        return result
    try:
        metrics = _extract_metrics(log_file, xml_output)
    except Exception as e:
        result = {'script_id': script_id, 'status': 'failed', 'error': f'指标提取失败: {e}'}
        _finish_single(task_id, 'failed', 100, '指标提取失败', result, flask_app, log_id=_log_id)
        return result
    _update_task_status(flask_app, task_id, 'analyzing', progress=70, message='正在分析测试结果...')
    try:
        html_table = _convert_xml_to_html_table(xml_output)
        ai_report = ''
        try:
            ai = AIService.create()
            with open(xml_output, 'r', encoding='utf-8') as xf:
                metrics_xml = xf.read()
            ai_prompt = f"你是一位性能测试架构师。请根据以下 JMeter 性能指标生成中文分析报告。\n指标：\n{metrics_xml}"
            ai_report = ai.generate_text(ai_prompt) or ''
        except Exception:
            pass
        report_service.generate_html_report(html_table, ai_report, report_html, test_name=test_name)
    except Exception as e:
        print(f"[_run_jmeter_single] 报告生成失败: {e}")
    _update_task_status(flask_app, task_id, 'reporting', progress=95, message='正在生成 HTML 报告...')
    result = {'script_id': script_id, 'status': 'completed', 'metrics': metrics}
    _finish_single(task_id, 'completed', 100, '执行完成', result, flask_app, log_id=_log_id)
    return result


def _finish_single(task_id, status, progress, message, result, flask_app, log_id=None):
    """批量执行中单个任务完成后的 DB 持久化（使用 transition_to 守卫）"""
    try:
        with flask_app.app_context():
            task = TestTask.query.filter_by(task_id=task_id).first()
            if task:
                try:
                    task.transition_to(status, progress=progress, message=message, commit=False)
                except InvalidStateTransitionError:
                    task.status = status
                    task.progress = progress
                    task.message = message
                task.end_time = datetime.now()
                if task.start_time:
                    task.total_duration = int((task.end_time - task.start_time).total_seconds())
                db.session.commit()
            if task and task.report_file_path:
                try:
                    report_id = str(uuid.uuid4())
                    file_size = 0
                    if os.path.exists(task.report_file_path):
                        file_size = os.path.getsize(task.report_file_path)
                    report = TestReport(
                        report_id=report_id, task_id=task_id,
                        task_name=task.task_name, report_type='html',
                        file_name=os.path.basename(task.report_file_path),
                        file_path=task.report_file_path,
                        file_size=file_size,
                        status='generated' if status == 'completed' else 'failed',
                        created_by=task.created_by
                    )
                    db.session.add(report)
                    db.session.commit()
                except Exception as e:
                    print(f'[_finish_single] TestReport create error: {e}')
                    db.session.rollback()
            if log_id:
                try:
                    log_entry = db.session.get(AiResponseLog, log_id)
                    if log_entry:
                        log_entry.status = 'success' if status == 'completed' else status
                        if status in ('failed', 'stopped'):
                            log_entry.error_message = message
                        db.session.commit()
                except Exception as e:
                    print(f'[_finish_single] AiResponseLog update error: {e}')
                    db.session.rollback()
    except Exception as e:
        print(f"[_finish_single] error: {e}")


def _jmeter_run_batch_job(batch_id, flask_app):
    from models import BatchJob
    import json as _json
    results = []
    with flask_app.app_context():
        while True:
            job = db.session.get(BatchJob, batch_id)
            if not job or job.status == 'stopped':
                break
            scripts = _json.loads(job.scripts_json or '[]')
            if job.current >= job.total:
                job.status = 'completed'
                db.session.commit()
                try:
                    log = AiResponseLog.query.filter_by(req_id=batch_id, req_type='batch_execute').first()
                    if log:
                        log.status = 'success'
                        db.session.commit()
                except Exception as e:
                    print(f'[WARN] AiResponseLog update failed: {e}')
                break
            sid = scripts[job.current]
            user_id = job.created_by
            try:
                r = _run_jmeter_single(sid, f"batch_{sid[:8]}", flask_app, created_by=user_id)
                results.append(r)
            except Exception as e:
                results.append({'script_id': sid, 'status': 'failed', 'error': str(e)})
            job.current += 1
            job.results_json = _json.dumps(results)
            job.last_heartbeat = datetime.now()
            db.session.commit()


@execute_bp.route('/batch-result/<batch_id>', methods=['GET'])
def batch_result_jmeter(batch_id):
    from models import BatchJob
    import json as _json
    job = db.session.get(BatchJob, batch_id)
    if not job:
        return jsonify({'success': False, 'error': '批量任务不存在'}), 404
    return jsonify({
        'success': True, 'name': job.name, 'status': job.status, 'total': job.total,
        'current': job.current,
        'results': _json.loads(job.results_json or '[]'),
        'scripts': _json.loads(job.scripts_json or '[]'),
        'last_heartbeat': job.last_heartbeat.isoformat() if job.last_heartbeat else None,
        'created_at': job.created_at.isoformat() if job.created_at else None
    })


@execute_bp.route('/batch-list', methods=['GET'])
def batch_list_jmeter():
    from models import BatchJob
    import json as _json
    jobs = BatchJob.query.order_by(BatchJob.created_at.desc()).limit(50).all()
    return jsonify({
        'success': True, 'batches': [{
            'batch_id': j.id, 'name': j.name, 'status': j.status,
            'total': j.total, 'current': j.current,
            'results': _json.loads(j.results_json or '[]'),
            'last_heartbeat': j.last_heartbeat.isoformat() if j.last_heartbeat else None,
            'created_at': j.created_at.isoformat() if j.created_at else None
        } for j in jobs]
    })


@execute_bp.route('/batch-stop/<batch_id>', methods=['POST'])
@login_required
def batch_stop_jmeter(batch_id):
    from models import BatchJob
    job = db.session.get(BatchJob, batch_id)
    if not job:
        return jsonify({'success': False, 'error': 'batch不存在'}), 404
    if job.status != 'running':
        return jsonify({'success': False, 'error': f'状态是{job.status}'}), 400
    job.status = 'stopped'
    db.session.commit()
    return jsonify({'success': True, 'status': 'stopped'})


# ═══════════════════════════════════════════════════════════
# Jenkins 集成
# ═══════════════════════════════════════════════════════════
@execute_bp.route('/jenkins/execute', methods=['POST'])
@login_required
def jenkins_execute_jmeter():
    data = request.get_json() or {}
    script_id = data.get('script_id', '').strip()
    script_name = data.get('script_name', '').strip()
    callback_url = data.get('callback_url', '')

    if not script_id and script_name:
        from models import JmeterScript
        clean_name = script_name.replace('.jmx', '')
        rec = JmeterScript.query.filter_by(name=script_name).order_by(JmeterScript.created_at.desc()).first()
        if not rec:
            rec = JmeterScript.query.filter(JmeterScript.name.like(f'{clean_name}%')).order_by(JmeterScript.created_at.desc()).first()
        if not rec:
            rec = JmeterScript.query.filter(JmeterScript.name.like(f'%{clean_name}%')).order_by(JmeterScript.created_at.desc()).first()
        if rec:
            script_id = rec.script_id
    if not script_id:
        return jsonify({'success': False, 'error': '请提供 script_id 或 script_name'}), 400

    date_str = date.today().strftime('%Y%m%d')
    test_name = data.get('test_name', f"jenkins_{date_str}_{script_id[:8]}")

    # 重名检查：使用 TestTask.ACTIVE_STATUSES
    dup = TestTask.query.filter(
        TestTask.script_id == script_id,
        TestTask.status.in_(TestTask.ACTIVE_STATUSES)
    ).first()
    if dup:
        return jsonify({'success': False, 'error': '该脚本已在执行中，请等待完成'}), 409

    script_file = None
    suffix = f"_{script_id}.jmx"
    for filename in os.listdir(Config.SCRIPT_DIR):
        if filename.endswith(suffix):
            script_file = os.path.join(Config.SCRIPT_DIR, filename)
            break
    if not script_file or not os.path.exists(script_file):
        return jsonify({'success': False, 'error': '脚本不存在'}), 404

    jmeter_path = Config.get_jmeter_path()
    if not os.path.exists(jmeter_path):
        return jsonify({'success': False, 'error': f'JMeter 未找到: {jmeter_path}'}), 400

    counter = _get_test_counter(test_name)
    log_file = os.path.join(Config.LOG_DIR, f"{test_name}{date_str}_{counter}_result.csv")
    xml_output = os.path.join(Config.LOG_DIR, f"{test_name}{date_str}_{counter}_metrics.xml")
    report_name = f"{test_name}{date_str}_{counter}_report.html"
    report_html = os.path.join(Config.REPORT_DIR, report_name)
    test_id = str(uuid.uuid4())

    try:
        task_record = TestTask(
            task_id=test_id, task_name=test_name, script_id=script_id,
            script_name=os.path.basename(script_file),
            status='pending', progress=0, message='准备执行...',
            log_file_path=log_file, csv_file_path=log_file,
            xml_file_path=xml_output, report_file_path=report_html,
            start_time=datetime.now(), created_by=_get_user_id()
        )
        db.session.add(task_record)
        db.session.commit()
    except Exception as e:
        print(f"[Jenkins] TestTask persist error: {e}")
        db.session.rollback()

    _log_id = None
    try:
        log_entry = AiResponseLog(
            req_id=test_id, req_type='execute',
            req_prompt=f"Jenkins JMeter execute: {test_name}",
            response='', model='jmeter',
            script_name=os.path.basename(script_file),
            status='running', created_by=_get_user_id()
        )
        db.session.add(log_entry)
        db.session.commit()
        _log_id = log_entry.id
    except Exception as e:
        print(f"[Jenkins] AiResponseLog persist error: {e}")
        db.session.rollback()

    with _test_tasks_lock:
        _test_tasks[test_id] = {
            '_status': 'pending', '_progress': 0,
            'test_name': test_name, 'script_id': script_id,
            'created_at': datetime.now().isoformat(),
            'created_by': _get_user_id(),
            '_log_id': _log_id,
            'files': {'script': script_file, 'log': log_file, 'xml': xml_output,
                      'report': report_html, 'report_filename': report_name}
        }

    os.makedirs(Config.LOG_DIR, exist_ok=True)
    os.makedirs(Config.REPORT_DIR, exist_ok=True)

    flask_app = current_app._get_current_object()
    thread = threading.Thread(
        target=_execute_test_pipeline,
        args=(flask_app, test_id, jmeter_path, script_file, log_file, xml_output, report_html)
    )
    thread.daemon = True
    thread.start()

    if callback_url:
        threading.Thread(target=_jmeter_callback_poll, args=(test_id, callback_url, flask_app), daemon=True).start()
        return jsonify({'success': True, 'test_id': test_id, 'status': 'pending', 'message': '已提交，执行完成后回调通知'})
    return jsonify({'success': True, 'test_id': test_id, 'status': 'pending'})


def _jmeter_callback_poll(test_id, callback_url, flask_app):
    with flask_app.app_context():
        max_wait = 660
        waited = 0
        while waited < max_wait:
            time_module.sleep(5)
            waited += 5
            with _test_tasks_lock:
                rt = _test_tasks.get(test_id, {})
            status_val = rt.get('_status', 'pending')
            if status_val in ('completed', 'failed', 'stopped', 'error'):
                try:
                    _requests.post(callback_url, json={
                        'event': 'test_completed',
                        'test_id': test_id,
                        'status': status_val,
                        'progress': rt.get('_progress', 100),
                        'message': rt.get('_message', ''),
                        'report_url': f'http://ai_jmeter_backend:5000/api/report/download/{test_id}',
                        'success': status_val == 'completed',
                    }, timeout=15)
                except Exception as e:
                    print(f'[WARN] JMeter Jenkins callback failed: {e}')
                break
        else:
            with _test_tasks_lock:
                rt = _test_tasks.get(test_id, {})
            final_status = rt.get('_status', 'pending')
            err_msg = f'JMeter callback poll timeout: waited {max_wait}s, final status={final_status}'
            print(f'[WARN] {err_msg}')
            try:
                _requests.post(callback_url, json={
                    'event': 'test_completed',
                    'test_id': test_id,
                    'status': 'timeout',
                    'progress': rt.get('_progress', 0),
                    'message': err_msg,
                    'report_url': '',
                    'success': False,
                    'error': err_msg
                }, timeout=15)
            except Exception as e:
                print(f'[WARN] JMeter Jenkins timeout callback failed: {e}')


# ═══════════════════════════════════════════════════════════
# V2 两层架构 — 套件执行管理（暂未实现，保留接口）
# ═══════════════════════════════════════════════════════════
@execute_bp.route('/suite', methods=['POST'])
@login_required
def create_test_suite():
    try:
        data = request.get_json()
        if not data or 'name' not in data:
            return jsonify({'success': False, 'message': '缺少必要参数: name'}), 400
        if not data.get('project_id'):
            return jsonify({'success': False, 'message': '缺少必要参数: project_id'}), 400
        suite_id = str(uuid.uuid4()).replace('-', '')
        suite = TestSuite(
            suite_id=suite_id,
            name=data['name'],
            description=data.get('description', ''),
            project_id=data['project_id'],
            created_by=_get_user_id()
        )
        db.session.add(suite)
        db.session.commit()
        return jsonify({'success': True, 'suite': suite.to_dict()})
    except Exception as e:
        db.session.rollback()
        current_app.logger.error(f"创建套件失败: {str(e)}")
        return jsonify({'success': False, 'message': f'创建失败: {str(e)}'}), 500

