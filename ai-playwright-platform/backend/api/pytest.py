from flask import Blueprint, request, jsonify, g, current_app
import os, sys, uuid, subprocess, threading, time, re, shlex
import requests as _requests
from datetime import datetime

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from models import db, PytestScript, PytestTask, AiResponseLog, BatchJob
import json as _json
from api.auth import login_required

pytest_bp = Blueprint('pytest', __name__)

def _uid():
    try: return g.current_user.id
    except: return None

SCRIPTS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'storage', 'pytest_scripts')
RESULTS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'storage', 'pytest_results')
_store = {}
_lock = threading.Lock()

os.makedirs(SCRIPTS_DIR, exist_ok=True)
os.makedirs(RESULTS_DIR, exist_ok=True)

def _clean():
    with _lock:
        dead = [k for k, v in _store.items() if v.get('status') not in ('running', 'pending')]
        for k in dead[:max(0, len(_store) - 50)]:
            _store.pop(k, None)

def _record(script_id):
    return PytestScript.query.filter_by(script_id=script_id).first()

def _serializable(record):
    if not record:
        return None
    return {c: getattr(record, c) for c in [
        'script_id', 'name', 'script_path', 'content', 'status',
        'created_by', 'created_at', 'updated_at'
    ] if hasattr(record, c)}

@login_required
@pytest_bp.route('/generate', methods=['POST'])
def generate_pytest():
    """AI 生成 Python pytest 测试脚本"""
    data = request.get_json()
    requirement = data.get('requirement', '')
    name = data.get('name', f"test_{datetime.now().strftime('%Y%m%d_%H%M%S')}")
    if not requirement:
        return jsonify({'success': False, 'error': '请提供测试需求描述'}), 400

    try:
        existing = [f for f in os.listdir(SCRIPTS_DIR)
                    if f.startswith(name) and f.endswith('.py')]
        if existing:
            return jsonify({'success': False, 'error': '同名脚本已存在，请修改名称'}), 409
    except: pass

    script_id = str(uuid.uuid4())
    script_path = os.path.join(SCRIPTS_DIR, f"{name}.py")

    try:
        from services.ai_service import AIService
        ai = AIService.create()

        # 使用 Prompt 模板（如果指定）
        prompt_template_id = data.get('prompt_template_id')
        if prompt_template_id:
            from models import PromptTemplate
            tmpl = PromptTemplate.query.get(int(prompt_template_id))
            if tmpl and tmpl.is_active:
                prompt = tmpl.content.replace('{requirement}', requirement)
            else:
                prompt = None
        else:
            prompt = None

        if not prompt:
            prompt = (
                "你是一位白盒测试专家，请根据以下测试需求，生成一个完整的 Python pytest 测试脚本。\n\n"
                "## 测试需求\n" + requirement + "\n\n"
                "## 白盒测试要求\n"
                "1. **分支/决策覆盖**：被测函数的每个 if/elif/else 分支都必须有测试用例覆盖\n"
                "2. **条件覆盖**：每个布尔子条件的 True/False 都要覆盖\n"
                "3. **路径覆盖**：覆盖函数内所有可能的执行路径（含循环），包括循环0次/1次/n次\n"
                "4. **边界值测试**：测试边界条件（零、负数、最大值、空集合、索引边界等）\n"
                "5. **异常路径**：使用 `with pytest.raises` 验证预期异常\n"
                "6. **参数化**：使用 `@pytest.mark.parametrize` 合并多组输入/输出，减少重复代码\n"
                "7. **Mock 模拟**：如果涉及外部依赖（数据库、网络、文件），使用 mocker fixture（pytest-mock）隔离\n"
                "8. **数据流**：关注变量定义-使用路径是否异常（如未初始化、空值传递等）\n\n"
                "## 格式要求\n"
                "1. 使用 pytest 框架，测试函数以 test_ 开头\n"
                "2. 使用 assert 进行断言，每个测试只验证一个逻辑点\n"
                "3. 输出可直接运行的 Python 代码：pytest test_xxx.py -v --cov --cov-branch\n"
                "4. 只输出 Python 代码，不要 markdown 包裹，不要解释\n"
                "5. 代码第一行必须是 # -*- coding: utf-8 -*-\n"
            )
        result = ai.generate_text(prompt)
        if isinstance(result, str):
            code = result
        else:
            code = result.get('content', '') or result.get('text', '')
        code = re.sub(r'^```(?:python)?\s*', '', code, flags=re.MULTILINE).strip()
        code = re.sub(r'```\s*$', '', code, flags=re.MULTILINE).strip()
        try:
            ai_log = AiResponseLog(
                platform='playwright', req_type='generate',
                req_id=script_id, req_prompt=prompt,
                resp_content=code.encode('utf-8') if code else None,
                model=ai.model_name if hasattr(ai, 'model_name') else None,
                script_name=name,
                created_by=_uid(),
                status='success' if code and len(code) > 20 else 'failed',
                error_message=None if code and len(code) > 20 else 'AI returned empty or short content'
            )
            db.session.add(ai_log)
            db.session.commit()
        except Exception as log_err:
            db.session.rollback()
            print(f'[WARN] AiResponseLog failed: {log_err}')
        if not code or len(code) < 20:
            return jsonify({'success': False, 'error': 'AI 未返回有效代码'}), 500

        # Python 语法验证 + AI 修正循环（最多 3 次）
        import tempfile, subprocess, py_compile
        for attempt in range(3):
            tmp_fd, tmp_path = tempfile.mkstemp(suffix='.py')
            with os.fdopen(tmp_fd, 'w', encoding='utf-8') as f:
                f.write(code)
            try:
                py_compile.compile(tmp_path, doraise=True)
                os.unlink(tmp_path)
                break
            except py_compile.PyCompileError as e:
                os.unlink(tmp_path)
                brief_error = str(e)[-500:]
            except Exception:
                os.unlink(tmp_path)
                break

            if attempt < 2:
                fix_prompt = f"{prompt}\n\n---\n以上脚本有 Python 语法错误，请修正后重新输出完整代码：\n{brief_error}"
                result = ai.generate_text(fix_prompt)
                if isinstance(result, str):
                    fix_code = result
                else:
                    fix_code = result.get('content', '') or result.get('text', '')
                fix_code = re.sub(r'^```(?:python)?\s*', '', fix_code, flags=re.MULTILINE).strip()
                fix_code = re.sub(r'```\s*$', '', fix_code, flags=re.MULTILINE).strip()
                try:
                    ai_log = AiResponseLog(
                        platform='playwright', req_type='fix',
                        req_id=script_id, req_prompt=fix_prompt,
                        resp_content=fix_code.encode('utf-8') if fix_code else None,
                        model=ai.model_name if hasattr(ai, 'model_name') else None,
                        script_name=name,
                        created_by=_uid(),
                        status='success' if fix_code and len(fix_code) > 20 else 'failed',
                        error_message=None if fix_code and len(fix_code) > 20 else 'AI returned empty content'
                    )
                    db.session.add(ai_log)
                    db.session.commit()
                except Exception as log_err:
                    db.session.rollback()
                    print(f'[WARN] AiResponseLog failed: {log_err}')
                code = fix_code
            else:
                if prompt_template_id:
                    try:
                        from models import PromptTemplate
                        import json
                        pt = PromptTemplate.query.get(int(prompt_template_id))
                        if pt:
                            improve_prompt = f"""原始 Prompt 模板：
{pt.content}

以上模板生成的 Pytest 脚本验证失败，错误信息：
{brief_error}

请分析原因，给出 1-2 条改进模板的简短建议。直接输出列表，每行一条。"""
                            suggestion = ai.generate_text(improve_prompt)
                            try:
                                ai_log = AiResponseLog(
                                    platform='playwright', req_type='improve',
                                    req_id=script_id, req_prompt=improve_prompt,
                                    resp_content=suggestion.encode('utf-8') if suggestion else None,
                                    model=ai.model_name if hasattr(ai, 'model_name') else None,
                                    script_name=name,
                                    template_name=pt.name if pt else None,
                                    created_by=_uid(),
                                    status='success' if suggestion and len(suggestion) > 10 else 'failed',
                                    error_message=None if suggestion and len(suggestion) > 10 else 'Suggestion too short'
                                )
                                db.session.add(ai_log)
                                db.session.commit()
                            except Exception as log_err:
                                db.session.rollback()
                                print(f'[WARN] AiResponseLog failed: {log_err}')
                            if suggestion and len(suggestion) > 10:
                                existing = json.loads(pt.fixes) if pt.fixes else []
                                lines = [l.strip().lstrip('-* ') for l in suggestion.strip().split('\n') if l.strip() and len(l.strip()) > 5]
                                new_fixes = existing + [l for l in lines if l not in existing]
                                pt.fixes = json.dumps(new_fixes[-10:], ensure_ascii=False)
                                db.session.add(pt)
                                db.session.commit()
                    except Exception as e:
                        print(f"[WARN] Pytest Prompt 模板优化失败: {e}")

        with open(script_path, 'w', encoding='utf-8') as f:
            f.write(code)
        record = PytestScript(
            script_id=script_id, name=name, script_path=script_path,
            content=code, status='generated', created_by=_uid(),
            project_id=None, environment_id=None
        )
        db.session.add(record)
        db.session.commit()
        return jsonify({'success': True, 'script_id': script_id, 'name': name,
                        'script_path': script_path, 'content': code})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500

@login_required
@pytest_bp.route('/list', methods=['GET'])
def list_pytest():
    keyword = request.args.get('keyword', '')
    q = PytestScript.query
    if keyword:
        q = q.filter(PytestScript.name.contains(keyword))
    records = q.order_by(PytestScript.created_at.desc()).all()

    from models import User
    user_ids = set(r.created_by for r in records if r.created_by)
    user_map = {}
    if user_ids:
        for u in User.query.filter(User.id.in_(list(user_ids))).all():
            user_map[u.id] = u.username

    result = []
    for r in records:
        d = _serializable(r)
        d['created_by_name'] = user_map.get(r.created_by, '-')
        result.append(d)

    return jsonify({'success': True, 'scripts': result})

@login_required
@pytest_bp.route('/import', methods=['POST'])
def import_pytest():
    data = request.get_json() or {}
    name = data.get('name', f"imported_{datetime.now().strftime('%Y%m%d_%H%M%S')}")
    code = data.get('content') or data.get('code', '')
    if not code:
        return jsonify({'success': False, 'error': '代码内容不能为空'}), 400
    script_id = str(uuid.uuid4())
    script_path = os.path.join(SCRIPTS_DIR, f"{name}.py")
    with open(script_path, 'w', encoding='utf-8') as f:
        f.write(code)
    record = PytestScript(
        script_id=script_id, name=name, script_path=script_path,
        content=code, status='generated', created_by=_uid(),
        project_id=None, environment_id=None
    )
    db.session.add(record)
    db.session.commit()
    return jsonify({'success': True, 'script_id': script_id, 'script_path': script_path})

@login_required
@pytest_bp.route('/execute', methods=['POST'])
def execute_pytest():
    """执行 pytest 测试"""
    data = request.get_json()
    scan_id = data.get('script_id', '')
    test_dir = data.get('test_dir', SCRIPTS_DIR)
    pytest_args_extra = data.get('pytest_args', '')

    if not scan_id:
        return jsonify({'success': False, 'error': '请提供脚本 ID'}), 400

    record = _record(scan_id)
    if not record:
        return jsonify({'success': False, 'error': '脚本不存在'}), 404
    script_path = record.script_path

    # 重名检查
    dup = PytestTask.query.filter_by(script_id=scan_id).filter(PytestTask.status.in_(['running', 'pending'])).first()
    if dup:
        return jsonify({'success': False, 'error': '该脚本已在执行中，请等待完成'}), 409
    name = record.name

    if not script_path or not os.path.exists(script_path):
        # 文件丢失，尝试从 DB 恢复
        if record.content:
            os.makedirs(os.path.dirname(script_path), exist_ok=True)
            with open(script_path, 'w', encoding='utf-8') as f:
                f.write(record.content)
        else:
            return jsonify({'success': False, 'error': '脚本文件不存在且无备份'}), 404

    PYTEST_BIN = os.environ.get('PYTEST_BIN', '/usr/local/bin/pytest')
    exec_id = f"{name}_{datetime.now().strftime('%H%M%S%f')}"

    cmd = [PYTEST_BIN, script_path, '-v', '--tb=short', '--color=no', '-rA']
    if pytest_args_extra:
        cmd.extend(shlex.split(pytest_args_extra))

    _clean()
    with _lock:
        _store[exec_id] = {'status': 'running', 'name': name, 'script': script_path}

    # 创建 PytestTask
    try:
        task = PytestTask(
            task_id=exec_id, task_name=name, script_id=scan_id,
            progress=30, message='执行中...',
            pytest_args=' '.join(cmd),
            created_by=_uid()
        )
        task.start()
        db.session.add(task)
        db.session.commit()
    except Exception:
        db.session.rollback()

    flask_app = current_app._get_current_object()

    def run():
        with flask_app.app_context():
            start = time.time()
            try:
                result = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
                elapsed = int(time.time() - start)
                summary = (result.stdout or '') + (result.stderr or '')
                p_m = re.search(r'(\d+) passed', summary)
                f_m = re.search(r'(\d+) failed', summary)
                e_m = re.search(r'(\d+) error', summary)
                p = int(p_m.group(1)) if p_m else 0
                f = int(f_m.group(1)) if f_m else 0
                e = int(e_m.group(1)) if e_m else 0
                status = 'completed' if result.returncode == 0 else ('failed' if f > 0 else 'error')
                report_path = os.path.join(RESULTS_DIR, f"{exec_id}_report.html")
                with open(report_path, 'w', encoding='utf-8') as rf:
                    rf.write(f"<html><body><pre>{summary[-50000:]}</pre></body></html>")
                with _lock:
                    _store[exec_id] = {
                        'status': status, 'returncode': result.returncode,
                        'passed': p, 'failed': f, 'errors': e,
                        'elapsed': elapsed, 'summary': summary[-2000:],
                        'report_path': report_path,
                        'stdout': result.stdout[-3000:] if result.stdout else '',
                        'stderr': result.stderr[-1000:] if result.stderr else ''
                    }
                if record:
                    try:
                        task = PytestTask.query.filter_by(task_id=exec_id).first()
                        if task:
                            # Dispatch to state transition method
                            if status == 'completed':
                                task.complete()
                            elif status == 'failed':
                                task.fail()
                            else:
                                task.mark_error()
                            task.duration = elapsed
                            task.result_path = report_path
                            task.pytest_args = ' '.join(cmd)
                            task.progress = 100
                            task.message = '执行完成'
                            db.session.commit()
                    except Exception:
                        pass
            except subprocess.TimeoutExpired:
                with _lock:
                    _store[exec_id] = {'status': 'timeout'}
                try:
                    task = PytestTask.query.filter_by(task_id=exec_id).first()
                    if task:
                        task.mark_timeout()
                        task.progress = 100
                        task.message = '执行超时'
                        db.session.commit()
                except Exception:
                    pass
            except Exception as ex:
                with _lock:
                    _store[exec_id] = {'status': 'error', 'error': str(ex)}
                try:
                    task = PytestTask.query.filter_by(task_id=exec_id).first()
                    if task:
                        task.mark_error()
                        task.progress = 100
                        task.message = str(ex)[:200]
                        db.session.commit()
                except Exception:
                    pass

    threading.Thread(target=run, daemon=True).start()
    return jsonify({'success': True, 'execution_id': exec_id, 'message': '测试已开始执行'})


# ============================================================
# 批量执行（MeterSphere 队列模式）
# ============================================================
_pytest_batch_lock = threading.Lock()


def _run_pytest_file(script_id, flask_app, batch=None):
    """执行单个 pytest 脚本，返回结果"""
    with flask_app.app_context():
        record = _record(script_id)
        if not record:
            return {'status': 'error', 'script_id': script_id, 'error': '脚本不存在'}
        script_path = record.script_path
        name = record.name
        if not script_path or not os.path.exists(script_path):
            if record.content:
                os.makedirs(os.path.dirname(script_path), exist_ok=True)
                with open(script_path, 'w', encoding='utf-8') as f:
                    f.write(record.content)
            else:
                return {'status': 'error', 'script_id': script_id, 'error': '脚本文件不存在且无备份'}

        PYTEST_BIN = os.environ.get('PYTEST_BIN', '/usr/local/bin/pytest')
        exec_id = f"{name}_{datetime.now().strftime('%H%M%S%f')}"
        cmd = [PYTEST_BIN, script_path, '-v', '--tb=short', '--color=no', '-rA']
        start = time.time()

        try:
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
            elapsed = int(time.time() - start)
            summary = (result.stdout or '') + (result.stderr or '')
            p_m = re.search(r'(\d+) passed', summary)
            f_m = re.search(r'(\d+) failed', summary)
            e_m = re.search(r'(\d+) error', summary)
            p = int(p_m.group(1)) if p_m else 0
            f = int(f_m.group(1)) if f_m else 0
            e = int(e_m.group(1)) if e_m else 0
            status = 'completed' if result.returncode == 0 else ('failed' if f > 0 else 'error')
            report_path = os.path.join(RESULTS_DIR, f"{exec_id}_report.html")
            with open(report_path, 'w', encoding='utf-8') as rf:
                rf.write(f"<html><body><pre>{summary[-50000:]}</pre></body></html>")

            # 更新 PytestTask
            try:
                task = PytestTask.query.filter_by(task_id=exec_id).first()
                if task:
                    # Dispatch to state transition method
                    if status == 'completed':
                        task.complete()
                    elif status == 'failed':
                        task.fail()
                    else:
                        task.mark_error()
                    task.duration = elapsed
                    task.result_path = report_path
                    task.pytest_args = ' '.join(cmd)
                    task.progress = 100
                    task.message = '执行完成' if status == 'completed' else '执行失败'
                    db.session.commit()
            except Exception: pass

            return {'status': status, 'script_id': script_id, 'name': name,
                    'report_path': report_path, 'elapsed': elapsed,
                    'passed': p, 'failed': f, 'error': None}
        except subprocess.TimeoutExpired:
            try:
                task = PytestTask.query.filter_by(task_id=exec_id).first()
                if task:
                    task.mark_timeout()
                    task.progress = 100
                    task.message = '执行超时'
                    db.session.commit()
            except Exception: pass
            return {'status': 'timeout', 'script_id': script_id, 'name': name, 'error': '执行超时'}
        except Exception as ex:
            try:
                task = PytestTask.query.filter_by(task_id=exec_id).first()
                if task:
                    task.mark_error()
                    task.progress = 100
                    task.message = str(ex)[:200]
                    db.session.commit()
            except Exception: pass
            return {'status': 'error', 'script_id': script_id, 'name': name, 'error': str(ex)}

@login_required
@pytest_bp.route('/batch-execute', methods=['POST'])
def batch_execute_pytest():
    """批量串行执行 pytest 脚本（DB 持久化）"""
    data = request.get_json() or {}
    script_ids = data.get('script_ids', [])
    if not script_ids or not isinstance(script_ids, list):
        return jsonify({'success': False, 'error': '请提供要执行的脚本ID列表'}), 400

    batch_id = f"pytest_batch_{datetime.now().strftime('%H%M%S%f')}"
    from flask import g

    from models import BatchJob
    import json as _json
    job = BatchJob(
        id=batch_id, total=len(script_ids), current=0,
        scripts_json=_json.dumps(script_ids), results_json=_json.dumps([]),
        created_by=(getattr(g, 'current_user', None) or type('x',(),{'id':None})()).id)
    job.start()
    db.session.add(job)
    db.session.commit()

    flask_app = current_app._get_current_object()
    threading.Thread(target=_pytest_run_batch_job, args=(batch_id, flask_app), daemon=True).start()
    return jsonify({'success': True, 'batch_id': batch_id, 'total': len(script_ids)})

def _pytest_run_batch_job(batch_id, flask_app):
    """一个后台线程顺序跑完所有任务，每步写 DB"""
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
                job.complete()
                db.session.commit()
                break

            sid = scripts[job.current]
            result = _run_pytest_file(sid, flask_app)

            results.append(result)
            job.current += 1
            job.results_json = _json.dumps(results)
            job.last_heartbeat = datetime.now()
            db.session.commit()

@login_required
@pytest_bp.route('/batch-result/<batch_id>', methods=['GET'])
def batch_result_pytest(batch_id):
    """从 DB 读取批量执行进度（重启不丢）"""
    from models import BatchJob
    import json as _json
    job = db.session.get(BatchJob, batch_id)
    if not job:
        return jsonify({'success': False, 'error': '批量任务不存在'}), 404
    return jsonify({
        'success': True, 'status': job.status, 'total': job.total,
        'current': job.current,
        'results': _json.loads(job.results_json or '[]'),
        'scripts': _json.loads(job.scripts_json or '[]')
    })

@pytest_bp.route('/batch-stop/<batch_id>', methods=['POST'])
@login_required
def batch_stop_pytest(batch_id):
    """停止批量执行"""
    from models import BatchJob
    job = db.session.get(BatchJob, batch_id)
    if not job:
        return jsonify({'success': False, 'error': '批量任务不存在'}), 404
    if job.status != 'running':
        return jsonify({'success': False, 'error': f'状态是{job.status}'}), 400
    job.cancel()
    db.session.commit()
    return jsonify({'success': True, 'message': '批量任务已停止'})

@pytest_bp.route('/batch-list', methods=['GET'])
@login_required
def batch_list_pytest():
    """列出所有 Pytest 批量任务（最近 50 条）"""
    jobs = BatchJob.query.filter(
        (BatchJob.id.like('pytest_batch_%')) | (BatchJob.id.like('pytest_gen_%')),
        BatchJob.created_by == _uid()
    ).order_by(BatchJob.created_at.desc()).limit(50).all()
    return jsonify({
        'success': True, 'items': [{
            'batch_id': j.id,
            'id': j.id,
            'name': j.name,
            'status': j.status,
            'total': j.total,
            'current': j.current,
            'results': _json.loads(j.results_json or '[]'),
            'last_heartbeat': j.last_heartbeat.isoformat() if j.last_heartbeat else None,
            'created_at': j.created_at.isoformat() if j.created_at else None
        } for j in jobs]
    })

@pytest_bp.route('/batch-generate', methods=['POST'])
@login_required
def batch_generate_pytest():
    """批量生成 Pytest 脚本（DB 持久化）"""
    data = request.get_json() or {}
    requirements = data.get('requirements', [])
    name = data.get('name', f"批量生成_{datetime.now().strftime('%m%d %H:%M')}")
    if not requirements or not isinstance(requirements, list):
        return jsonify({'success': False, 'error': '请提供需求列表（1~50条）'}), 400
    if len(requirements) > 50:
        return jsonify({'success': False, 'error': '最多支持50条'}), 400

    batch_id = f"pytest_gen_{datetime.now().strftime('%H%M%S%f')}"
    flask_app = current_app._get_current_object()
    job = BatchJob(
        id=batch_id, name=name, total=len(requirements), current=0,
        scripts_json=_json.dumps(requirements), results_json=_json.dumps([]),
        created_by=(getattr(g, 'current_user', None) or type('x',(),{'id':None})()).id)
    job.start()
    db.session.add(job)
    db.session.commit()

    threading.Thread(target=_pytest_gen_job, args=(batch_id, flask_app), daemon=True).start()
    return jsonify({'success': True, 'batch_id': batch_id, 'total': len(requirements), 'name': name})


def _pytest_gen_job(batch_id, flask_app):
    """后台线程：逐个生成 Pytest 脚本"""
    results = []
    with flask_app.app_context():
        while True:
            job = db.session.get(BatchJob, batch_id)
            if not job or job.status == 'stopped':
                break
            reqs = _json.loads(job.scripts_json or '[]')
            if job.current >= len(reqs):
                job.complete()
                db.session.commit()
                break

            req = reqs[job.current]
            try:
                ai_result, raw_prompt, raw_resp = _gen_single_pytest(req)
                result = ai_result
                try:
                    ai_log = AiResponseLog(
                        platform='pytest', req_type='batch_generate',
                        req_id=batch_id, req_prompt=raw_prompt,
                        resp_content=raw_resp.encode('utf-8') if raw_resp else None,
                        model=None,
                        script_name=req.get('name', ''),
                        status='success' if result.get('status') == 'success' else 'failed',
                        error_message=result.get('error')
                    )
                    db.session.add(ai_log)
                    db.session.commit()
                except Exception as log_err:
                    db.session.rollback()
                    print(f'[WARN] AiResponseLog failed: {log_err}')
            except Exception as gen_err:
                result = {'name': req.get('name', ''), 'status': 'failed', 'error': str(gen_err)}
            results.append(result)

            job.current += 1
            job.results_json = _json.dumps(results)
            job.last_heartbeat = datetime.now()
            db.session.commit()


def _gen_single_pytest(req):
    """生成单个 Pytest 脚本，返回 (dict, prompt, raw_response)"""
    req_name = req.get('name', f"test_{datetime.now().strftime('%Y%m%d_%H%M%S')}")
    requirement = req.get('requirement', '')

    if not requirement:
        return {'name': req_name, 'status': 'failed', 'error': '需求为空'}, '', ''

    # 检查同名
    existing = [f for f in os.listdir(SCRIPTS_DIR)
                if f.startswith(req_name) and f.endswith('.py')]
    if existing:
        return {'name': req_name, 'status': 'failed', 'error': '同名脚本已存在'}, '', ''

    try:
        from services.ai_service import AIService
        ai = AIService.create()

        prompt = (
            "你是一位白盒测试专家，请根据以下测试需求，生成一个完整的 Python pytest 测试脚本。\n\n"
            "## 测试需求\n" + requirement + "\n\n"
            "## 白盒测试要求\n"
            "1. 使用 `pytest` 测试框架\n"
            "2. 优先使用 `assert` 进行断言\n"
            "3. 使用 `@pytest.fixture` 管理测试上下文\n"
            "4. 每个测试函数命名以 `test_` 开头\n"
            "5. 适当使用 `@pytest.mark.parametrize` 参数化测试\n"
            "6. 包含 `if __name__ == '__main__': pytest.main()` 入口\n\n"
            "## 格式要求\n"
            "只输出 Python 代码，不要 markdown 包裹\n"
        )

        raw = ai.generate_text(prompt)
        if isinstance(raw, dict):
            code = raw.get('content', '') or raw.get('text', '')
        elif isinstance(raw, str):
            code = raw
        else:
            code = ''
        code = re.sub(r'^```(?:python|py)?\s*', '', code, flags=re.MULTILINE).strip()
        code = re.sub(r'```\s*$', '', code, flags=re.MULTILINE).strip()

        if not code or len(code) < 20:
            return {'name': req_name, 'status': 'failed', 'error': 'AI 未返回有效代码'}, prompt, raw if isinstance(raw, str) else ''

        script_id = str(uuid.uuid4())
        file_path = os.path.join(SCRIPTS_DIR, f"{req_name}.py")

        with open(file_path, 'w', encoding='utf-8') as f:
            f.write(code)

        from flask import g
        record = PytestScript(
            script_id=script_id,
            name=req_name,
            script_path=file_path,
            content=code,
            created_by=_uid(),
            status='generated',
            project_id=None,
            environment_id=None
        )
        db.session.add(record)
        db.session.commit()

        return {'name': req_name, 'status': 'success', 'script_id': script_id, 'file_path': file_path}, prompt, code
    except Exception as e:
        return {'name': req_name, 'status': 'failed', 'error': str(e)}, '', ''


@login_required
@pytest_bp.route('/result/<execution_id>', methods=['GET'])
def result_pytest(execution_id):
    with _lock:
        item = _store.get(execution_id, {})
    if not item:
        return jsonify({'success': False, 'error': '执行记录不存在或已清理'}), 404
    return jsonify({'success': True, **item})

@login_required
@pytest_bp.route('/status/<execution_id>', methods=['GET'])
def status_pytest(execution_id):
    with _lock:
        item = _store.get(execution_id, {})
    if not item:
        return jsonify({'success': False, 'error': '执行记录不存在'}), 404
    return jsonify({'success': True, 'status': item.get('status'), 'elapsed': item.get('elapsed')})

@login_required
@pytest_bp.route('/<scan_id>', methods=['GET'])
def get_pytest(scan_id):
    record = _record(scan_id)
    if not record:
        return jsonify({'success': False, 'error': '脚本不存在'}), 404
    return jsonify({'success': True, 'record': _serializable(record)})

@login_required
@pytest_bp.route('/<scan_id>', methods=['DELETE'])
def delete_pytest(scan_id):
    record = _record(scan_id)
    if not record:
        return jsonify({'success': False, 'error': '脚本不存在'}), 404
    if record.script_path and os.path.exists(record.script_path):
        os.remove(record.script_path)
    db.session.delete(record)
    db.session.commit()
    return jsonify({'success': True, 'message': '删除成功'})


# ============================================================
# 白盒测试一键执行（Jenkins Pipeline 集成）
# ============================================================
UNDER_TEST_DIR = '/app/under-test'

@login_required
@pytest_bp.route('/whitebox-execute', methods=['POST'])
def whitebox_execute():
    """
    白盒测试一键执行接口（供 Jenkins Pipeline 调用）
    流程：
    1. 读取 /app/under-test 下的被测代码
    2. AI 生成 pytest 白盒测试脚本
    3. 在容器内执行 pytest
    4. 返回执行结果
    """
    data = request.get_json() or {}
    test_dir = data.get('test_dir', UNDER_TEST_DIR)
    test_name = data.get('name', f"whitebox_{datetime.now().strftime('%Y%m%d_%H%M%S')}")
    pytest_args = data.get('pytest_args', '-v --tb=short --color=no')

    # 1. 检查被测代码目录
    if not os.path.isdir(test_dir):
        return jsonify({'success': False, 'error': f'被测代码目录不存在: {test_dir}'}), 400

    # 收集被测代码文件
    py_files = []
    for root, dirs, files in os.walk(test_dir):
        # 跳过 .git 和 __pycache__
        dirs[:] = [d for d in dirs if d not in ('.git', '__pycache__', 'node_modules', 'venv', '.venv')]
        for f in files:
            if f.endswith('.py') and not f.startswith('test_'):
                py_files.append(os.path.join(root, f))

    if not py_files:
        return jsonify({'success': False, 'error': f'目录 {test_dir} 下未找到 Python 源文件'}), 400

    # 读取所有源文件内容
    source_code = []
    for fp in py_files:
        try:
            with open(fp, 'r', encoding='utf-8') as f:
                content = f.read()
            rel_path = os.path.relpath(fp, test_dir)
            source_code.append(f"# === {rel_path} ===\n{content}")
        except Exception as e:
            source_code.append(f"# === {rel_path} === (读取失败: {e})")

    full_source = '\n\n'.join(source_code)

    # 2. AI 生成白盒测试
    try:
        from services.ai_service import AIService
        ai = AIService.create()

        prompt = (
            "你是一位资深白盒测试专家。请根据以下被测代码，生成完整的 Python pytest 白盒测试脚本。\n\n"
            "## 被测代码\n"
            "```python\n" + full_source + "\n```\n\n"
            "## 白盒测试要求\n"
            "1. **分支/决策覆盖**：被测函数的每个 if/elif/else 分支都必须有测试用例覆盖\n"
            "2. **条件覆盖**：每个布尔子条件的 True/False 都要覆盖\n"
            "3. **路径覆盖**：覆盖函数内所有可能的执行路径（含循环），包括循环0次/1次/n次\n"
            "4. **边界值测试**：测试边界条件（零、负数、最大值、空集合、索引边界等）\n"
            "5. **异常路径**：使用 `with pytest.raises` 验证预期异常\n"
            "6. **参数化**：使用 `@pytest.mark.parametrize` 合并多组输入/输出\n"
            "7. **Mock 模拟**：如果涉及外部依赖（数据库、网络、文件），使用 mocker fixture 隔离\n"
            "8. **数据流**：关注变量定义-使用路径是否异常\n\n"
            "## 格式要求\n"
            "1. 使用 pytest 框架，测试函数以 test_ 开头\n"
            "2. 使用 assert 进行断言\n"
            "3. 只输出 Python 代码，不要 markdown 包裹，不要解释\n"
            "4. 代码第一行必须是 # -*- coding: utf-8 -*-\n"
            "5. 被测模块的 import 路径请根据文件结构正确设置\n"
        )

        result = ai.generate_text(prompt)
        if isinstance(result, str):
            code = result
        else:
            code = result.get('content', '') or result.get('text', '')
        code = re.sub(r'^```(?:python)?\s*', '', code, flags=re.MULTILINE).strip()
        code = re.sub(r'```\s*$', '', code, flags=re.MULTILINE).strip()

        if not code or len(code) < 20:
            return jsonify({'success': False, 'error': 'AI 未返回有效测试代码'}), 500

    except Exception as e:
        return jsonify({'success': False, 'error': f'AI 生成失败: {str(e)}'}), 500

    # 3. 保存测试脚本到被测目录
    test_file = os.path.join(test_dir, f"test_{test_name}_{datetime.now().strftime('%H%M%S%f')}.py")
    with open(test_file, 'w', encoding='utf-8') as f:
        f.write(code)

    # 4. 安装被测代码依赖（如果有 requirements.txt）
    req_file = os.path.join(test_dir, 'requirements.txt')
    if os.path.exists(req_file):
        try:
            subprocess.run(
                [sys.executable, '-m', 'pip', 'install', '-r', req_file, '--quiet'],
                capture_output=True, text=True, timeout=120
            )
        except Exception as e:
            print(f'[WARN] pip install requirements failed: {e}')

    # 5. 执行 pytest
    PYTEST_BIN = os.environ.get('PYTEST_BIN', '/usr/local/bin/pytest')
    cmd = [PYTEST_BIN, test_file] + shlex.split(pytest_args)

    start = time.time()
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=600, cwd=test_dir)
        elapsed = int(time.time() - start)
        summary = (proc.stdout or '') + '\n' + (proc.stderr or '')

        p_m = re.search(r'(\d+) passed', summary)
        f_m = re.search(r'(\d+) failed', summary)
        e_m = re.search(r'(\d+) error', summary)
        passed = int(p_m.group(1)) if p_m else 0
        failed = int(f_m.group(1)) if f_m else 0
        errors = int(e_m.group(1)) if e_m else 0

        status = 'completed' if proc.returncode == 0 else ('failed' if failed > 0 else 'error')

        return jsonify({
            'success': True,
            'status': status,
            'returncode': proc.returncode,
            'passed': passed,
            'failed': failed,
            'errors': errors,
            'elapsed': elapsed,
            'test_file': test_file,
            'stdout': proc.stdout[-5000:] if proc.stdout else '',
            'stderr': proc.stderr[-2000:] if proc.stderr else '',
            'summary': summary[-3000:]
        })

    except subprocess.TimeoutExpired:
        return jsonify({'success': False, 'error': '测试执行超时（600秒）', 'status': 'timeout'}), 500
    except Exception as e:
        return jsonify({'success': False, 'error': f'测试执行异常: {str(e)}', 'status': 'error'}), 500


# ============================================================
# Jenkins 集成 API（不影响现有手动流程）
# ============================================================

import requests as _requests

@pytest_bp.route('/jenkins/generate', methods=['POST'])
@login_required
def jenkins_generate():
    """
    Jenkins 集成 - Step 1：生成测试脚本
    Jenkins → API：发起创建测试脚本请求
    API 内部：读取被测代码 → AI 生成 pytest → 保存入库
    API → Jenkins：返回 script_id（即"脚本创建完毕"消息）
    若提供 callback_url，额外异步 POST 通知 Jenkins
    """
    data = request.get_json() or {}
    code_dir = data.get('code_dir', UNDER_TEST_DIR)
    test_name = data.get('name', f"jenkins_{datetime.now().strftime('%Y%m%d_%H%M%S')}")
    callback_url = data.get('callback_url', '')

    # 1. 收集被测代码
    if not os.path.isdir(code_dir):
        return jsonify({'success': False, 'error': f'被测代码目录不存在: {code_dir}'}), 400

    py_files = []
    for root, dirs, files in os.walk(code_dir):
        dirs[:] = [d for d in dirs if d not in ('.git', '__pycache__', 'node_modules', 'venv', '.venv')]
        for f in files:
            if f.endswith('.py') and not f.startswith('test_'):
                py_files.append(os.path.join(root, f))

    if not py_files:
        return jsonify({'success': False, 'error': f'目录 {code_dir} 下未找到 Python 源文件'}), 400

    source_code = []
    for fp in py_files:
        try:
            with open(fp, 'r', encoding='utf-8') as f:
                content = f.read()
            rel_path = os.path.relpath(fp, code_dir)
            source_code.append(f"# === {rel_path} ===\n{content}")
        except Exception as e:
            source_code.append(f"# === {rel_path} === (读取失败: {e})")

    full_source = '\n\n'.join(source_code)

    # 2. AI 生成白盒测试脚本
    try:
        from services.ai_service import AIService
        ai = AIService.create()

        prompt = (
            "你是一位资深白盒测试专家。请根据以下被测代码，生成完整的 Python pytest 白盒测试脚本。\n\n"
            "## 被测代码\n"
            "```python\n" + full_source + "\n```\n\n"
            "## 白盒测试要求\n"
            "1. **分支/决策覆盖**：被测函数的每个 if/elif/else 分支都必须有测试用例覆盖\n"
            "2. **条件覆盖**：每个布尔子条件的 True/False 都要覆盖\n"
            "3. **路径覆盖**：覆盖函数内所有可能的执行路径（含循环），包括循环0次/1次/n次\n"
            "4. **边界值测试**：测试边界条件（零、负数、最大值、空集合、索引边界等）\n"
            "5. **异常路径**：使用 `with pytest.raises` 验证预期异常\n"
            "6. **参数化**：使用 `@pytest.mark.parametrize` 合并多组输入/输出\n"
            "7. **Mock 模拟**：如果涉及外部依赖，使用 mocker fixture 隔离\n\n"
            "## 格式要求\n"
            "1. 使用 pytest 框架，测试函数以 test_ 开头\n"
            "2. 使用 assert 进行断言\n"
            "3. 只输出 Python 代码，不要 markdown 包裹，不要解释\n"
            "4. 代码第一行必须是 # -*- coding: utf-8 -*-\n"
        )

        result = ai.generate_text(prompt)
        if isinstance(result, str):
            code = result
        else:
            code = result.get('content', '') or result.get('text', '')
        code = re.sub(r'^```(?:python)?\s*', '', code, flags=re.MULTILINE).strip()
        code = re.sub(r'```\s*$', '', code, flags=re.MULTILINE).strip()

        if not code or len(code) < 20:
            return jsonify({'success': False, 'error': 'AI 未返回有效测试代码'}), 500

        # 提前生成 script_id
        script_id = str(uuid.uuid4())

    except Exception as e:
        return jsonify({'success': False, 'error': f'AI 生成失败: {str(e)}'}), 500

    # 3. 保存脚本到 DB
    script_path = os.path.join(SCRIPTS_DIR, f"{test_name}.py")
    with open(script_path, 'w', encoding='utf-8') as f:
        f.write(code)

    record = PytestScript(
        script_id=script_id,
        name=test_name,
        script_path=script_path,
        content=code,
        status='generated',
        created_by=_uid(),
        project_id=None,
        environment_id=None
    )
    db.session.add(record)
    db.session.commit()

    # 3.5 写入 AiResponseLog
    try:
        ai_log = AiResponseLog(
            platform='pytest', req_type='jenkins_generate',
            req_id=script_id,
            req_prompt=prompt,
            resp_content=code.encode('utf-8') if code else None,
            model=ai.model_name if hasattr(ai, 'model_name') else None,
            script_name=test_name,
            status='success' if code and len(code) > 20 else 'failed',
            error_message=None if code and len(code) > 20 else 'AI returned empty or short content'
        )
        db.session.add(ai_log)
        db.session.commit()
    except Exception as log_err:
        db.session.rollback()
        current_app.logger.warning(f'AiResponseLog failed: {log_err}')

    # 4. 可选：异步回调通知 Jenkins
    if callback_url:
        def _notify_jenkins():
            try:
                _requests.post(
                    callback_url,
                    json={
                        'event': 'script_generated',
                        'script_id': script_id,
                        'name': test_name,
                        'status': 'generated'
                    },
                    timeout=10
                )
            except Exception as e:
                print(f'[WARN] Jenkins callback failed: {e}')
        threading.Thread(target=_notify_jenkins, daemon=True).start()

    return jsonify({
        'success': True,
        'script_id': script_id,
        'name': test_name,
        'status': 'generated',
        'script_path': script_path,
        'callback_sent': bool(callback_url)
    })


@pytest_bp.route('/jenkins/execute', methods=['POST'])
@login_required
def jenkins_execute():
    """
    Jenkins 集成 - Step 2：执行测试脚本
    Jenkins → API：携带 script_id 发起执行请求
    API 内部：调用 pytest 执行 → 结果入库（Playwright 前端可查看报告）
    API → Jenkins：返回完整执行结果（同步）或异步回调通知
    """
    data = request.get_json() or {}
    script_id = data.get('script_id', '')
    script_name = data.get('script_name', '').strip()
    pytest_args_extra = data.get('pytest_args', '-v --tb=short --color=no')
    code_dir = data.get('code_dir', '/app/under-test')
    callback_url = data.get('callback_url', '')

    if not script_id and script_name:
        rec = PytestScript.query.filter_by(name=script_name).order_by(PytestScript.created_at.desc()).first()
        if not rec:
            rec = PytestScript.query.filter(PytestScript.name.like(f'{script_name}%')).order_by(PytestScript.created_at.desc()).first()
        if rec:
            script_id = rec.script_id

    if not script_id:
        return jsonify({'success': False, 'error': '请提供 script_id'}), 400

    record = _record(script_id)
    if not record:
        return jsonify({'success': False, 'error': f'脚本不存在: {script_id}'}), 404

    # 重名检查
    dup = PytestTask.query.filter_by(script_id=script_id).filter(PytestTask.status.in_(['running', 'pending'])).first()
    if dup:
        return jsonify({'success': False, 'error': '该脚本已在执行中，请等待完成'}), 409

    # 有 callback_url → 异步执行，先返回 received
    if callback_url:
        flask_app = current_app._get_current_object()
        threading.Thread(
            target=_execute_and_callback,
            args=(script_id, pytest_args_extra, code_dir, callback_url, flask_app),
            daemon=True
        ).start()
        return jsonify({
            'success': True,
            'script_id': script_id,
            'status': 'received',
            'message': '测试已接收，将在后台执行并回调通知'
        })

    # 无 callback_url → 同步执行，直接返回结果
    result = _run_pytest_and_record(script_id, pytest_args_extra, code_dir)
    status_code = 200 if result.get('success') else 500
    return jsonify(result), status_code


def _run_pytest_and_record(script_id, pytest_args_extra, code_dir):
    """执行 pytest 并记录结果，返回 dict"""
    record = _record(script_id)
    if not record:
        return {'success': False, 'error': f'脚本不存在: {script_id}', 'status': 'error'}

    script_path = record.script_path
    if not script_path or not os.path.exists(script_path):
        if record.content:
            os.makedirs(os.path.dirname(script_path), exist_ok=True)
            with open(script_path, 'w', encoding='utf-8') as f:
                f.write(record.content)
        else:
            return {'success': False, 'error': '脚本文件不存在且无备份', 'status': 'error', 'script_id': script_id}

    PYTEST_BIN = os.environ.get('PYTEST_BIN', '/usr/local/bin/pytest')
    cmd = [PYTEST_BIN, script_path] + shlex.split(pytest_args_extra)

    # 创建 PytestTask
    exec_id = f"{record.name}_{script_id}_{datetime.now().strftime('%H%M%S%f')}"
    try:
        task = PytestTask(
            task_id=exec_id, task_name=record.name, script_id=script_id,
            progress=30, message='执行中...',
            pytest_args=' '.join(cmd),
            created_by=record.created_by
        )
        task.start()
        db.session.add(task)
        db.session.commit()
    except Exception:
        db.session.rollback()

    start = time.time()
    try:
        env = os.environ.copy()
        if code_dir and os.path.isdir(code_dir):
            env['PYTHONPATH'] = code_dir + (':' + env.get('PYTHONPATH', '')) if env.get('PYTHONPATH') else code_dir
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=600,
                              env=env, cwd=code_dir if os.path.isdir(code_dir) else None)
        elapsed = int(time.time() - start)
        summary = (proc.stdout or '') + '\n' + (proc.stderr or '')

        p_m = re.search(r'(\d+) passed', summary)
        f_m = re.search(r'(\d+) failed', summary)
        e_m = re.search(r'(\d+) error', summary)
        passed = int(p_m.group(1)) if p_m else 0
        failed = int(f_m.group(1)) if f_m else 0
        errors = int(e_m.group(1)) if e_m else 0

        status = 'completed' if proc.returncode == 0 else ('failed' if failed > 0 else 'error')

        report_path = os.path.join(RESULTS_DIR, f"{script_id}_{datetime.now().strftime('%H%M%S%f')}_jenkins_report.html")
        with open(report_path, 'w', encoding='utf-8') as rf:
            rf.write(f"<html><body><pre>{summary[-50000:]}</pre></body></html>")

        # 更新 PytestTask
        try:
            task = PytestTask.query.filter_by(task_id=exec_id).first()
            if task:
                # Dispatch to state transition method
                if status == 'completed':
                    task.complete()
                elif status == 'failed':
                    task.fail()
                else:
                    task.mark_error()
                task.duration = elapsed
                task.result_path = report_path
                task.pytest_args = ' '.join(cmd)
                task.progress = 100
                task.message = '执行完成' if status == 'completed' else '执行失败'
                db.session.commit()
        except Exception: pass

        return {
            'success': True,
            'status': status,
            'returncode': proc.returncode,
            'passed': passed,
            'failed': failed,
            'errors': errors,
            'elapsed': elapsed,
            'script_id': script_id,
            'report_url': f'http://ai_playwright_backend:5000/api/report/download/{script_id}',
            'stdout': proc.stdout[-5000:] if proc.stdout else '',
            'stderr': proc.stderr[-2000:] if proc.stderr else '',
            'summary': summary[-3000:]
        }

    except subprocess.TimeoutExpired:
        try:
            task = PytestTask.query.filter_by(task_id=exec_id).first()
            if task:
                task.mark_timeout(); task.progress = 100; task.message = '执行超时'
                db.session.commit()
        except Exception: pass
        return {'success': False, 'error': '测试执行超时（600秒）', 'status': 'timeout', 'script_id': script_id}
    except Exception as e:
        try:
            task = PytestTask.query.filter_by(task_id=exec_id).first()
            if task:
                task.mark_error(); task.progress = 100; task.message = str(e)[:200]
                db.session.commit()
        except Exception: pass
        return {'success': False, 'error': f'执行异常: {str(e)}', 'status': 'error', 'script_id': script_id}


def _execute_and_callback(script_id, pytest_args_extra, code_dir, callback_url, flask_app):
    """后台线程：执行 pytest，完成后 POST 回调 Jenkins"""
    with flask_app.app_context():
        result = _run_pytest_and_record(script_id, pytest_args_extra, code_dir)
        try:
            _requests.post(
                callback_url,
                json={
                    'event': 'test_completed',
                    'script_id': script_id,
                    'status': result.get('status', 'error'),
                    'passed': result.get('passed', 0),
                    'failed': result.get('failed', 0),
                    'errors': result.get('errors', 0),
                    'elapsed': result.get('elapsed', 0),
                    'report_url': result.get('report_url', ''),
                    'success': result.get('success', False),
                    'summary': result.get('summary', '')[:2000],
                    'error': result.get('error', '')
                },
                timeout=15
            )
        except Exception as e:
            print(f'[WARN] Jenkins callback failed: {e}')
