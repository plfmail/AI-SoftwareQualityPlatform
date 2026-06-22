"""
Playwright UI 测试 API
提供 Playwright 自动化测试脚本的生成、执行、报告功能
"""
from flask import Blueprint, request, jsonify, g, current_app
from datetime import datetime, timedelta
import os
import re
import shutil
import subprocess
import tempfile
import threading
import time
import uuid

sys_path = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
import sys
sys.path.insert(0, sys_path)

from models import db, PlaywrightScript, PlaywrightTask, AiResponseLog
from api.auth import login_required

playwright_bp = Blueprint('playwright', __name__)

def _uid():
    try: return g.current_user.id
    except: return None

# 存储路径
SCRIPTS_DIR = os.path.join(sys_path, 'storage', 'playwright_scripts')
RESULTS_DIR = os.path.join(sys_path, 'storage', 'playwright_results')
os.makedirs(SCRIPTS_DIR, exist_ok=True)
os.makedirs(RESULTS_DIR, exist_ok=True)

# 内存执行状态存储
_exec_store = {}
_exec_lock = threading.Lock()


def _clean_old():
    """清理超过50条的旧执行记录"""
    with _exec_lock:
        dead = [k for k, v in _exec_store.items()
                if v.get('status') not in ('running', 'pending')]
        for k in dead[:max(0, len(_exec_store) - 50)]:
            _exec_store.pop(k, None)


def _record(script_id):
    return PlaywrightScript.query.filter_by(script_id=script_id).first()


def _serialize(record):
    if not record:
        return None
    return {
        c: getattr(record, c, None)
        for c in [
            'script_id', 'name', 'description', 'content', 'file_path',
            'file_size', 'requirement', 'model_used', 'generation_time',
            'status', 'tags', 'browser', 'headless', 'viewport',
            'timeout', 'test_type', 'created_by', 'created_at', 'updated_at'
        ]
    }


# ============================================================
# 脚本管理
# ============================================================

@playwright_bp.route('/<script_id>/download', methods=['GET'])
@login_required
def download_script(script_id):
    """下载 Playwright 脚本文件"""
    record = PlaywrightScript.query.filter_by(script_id=script_id).first()
    if not record:
        return jsonify({'success': False, 'error': '脚本不存在'}), 404
    content = record.content or ''
    filename = (record.name or 'script') + '.spec.js'
    from flask import Response
    resp = Response(content, mimetype='text/plain')
    resp.headers['Content-Disposition'] = f'attachment; filename="{filename}"'
    return resp

@playwright_bp.route('/generate', methods=['POST'])
@login_required
def generate_script():
    """
    AI 生成 Playwright UI 测试脚本
    """
    try:
        data = request.get_json(force=True) or {}
    except Exception:
        data = {}

    requirement = data.get('requirement', '')
    name = data.get('name') or f"playwright_ui_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    browser = data.get('browser', 'chromium')
    headless = data.get('headless', True)
    viewport = data.get('viewport', {'width': 1280, 'height': 720})
    timeout = data.get('timeout', 30000)
    test_type = data.get('test_type', 'ui')

    if not requirement:
        return jsonify({'success': False, 'error': '请提供测试需求描述'}), 400

    script_id = str(uuid.uuid4())
    file_path = os.path.join(SCRIPTS_DIR, f"{name}.spec.js")

    # 检查重名
    if os.path.exists(file_path):
        return jsonify({'success': False, 'error': '同名脚本已存在，请修改名称'}), 409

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
            viewport_str = f"{viewport.get('width', 1280)}x{viewport.get('height', 720)}"
            prompt = (
                "你是一位 Playwright 自动化测试专家，请根据以下测试需求，生成一个完整的 JavaScript Playwright 测试脚本。\n\n"
                "## 测试需求\n" + requirement + "\n\n"
                "## Playwright 测试要求\n"
                "1. **页面导航**：使用 `page.goto()` 打开目标页面\n"
                "2. **元素定位**：优先使用 `getByRole`、`getByText`、`locator()` 语义化定位\n"
                "3. **交互模拟**：点击、输入等操作使用 `locator.click()`, `locator.fill()` 等\n"
                "4. **断言验证**：使用 `expect(locator).toBeVisible()`, `toHaveText()`, `toHaveTitle()` 等\n"
                "5. **等待策略**：使用 `page.waitForLoadState('networkidle')` 等待页面加载\n\n"
                "## 执行环境\n"
                "- Node.js 20 + @playwright/test（已安装）\n"
                "- 执行命令：`npx playwright test xxx.spec.js`\n"
                "- 浏览器：`" + browser + "`（headless=" + str(headless) + "）\n"
                "- 视口：" + viewport_str + "\n"
                "- 超时：" + str(timeout) + "ms\n\n"
                "## 格式要求\n"
                "1. 使用 CommonJS：const { test, expect } = require('@playwright/test');\n"
                "2. 每个测试用 `test('描述', async ({ page }) => { ... })` 定义\n"
                "3. 不要手动管理浏览器，Playwright Test 会自动处理\n"
                "4. 只输出 JavaScript 代码，不要 markdown 包裹，不要解释\n"
            )

        result = ai.generate_text(prompt)
        if isinstance(result, str):
            code = result
        else:
            code = result.get('content', '') or result.get('text', '')
        code = re.sub(r'^```(?:python)?\s*', '', code, flags=re.MULTILINE).strip()
        code = re.sub(r'```\s*$', '', code, flags=re.MULTILINE).strip()  # 移到 AiResponseLog 之前，确保存储的是清理后的代码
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

        # Node.js 语法验证 + AI 修正循环（最多 3 次）
        import tempfile, subprocess
        for attempt in range(3):
            tmp_fd, tmp_path = tempfile.mkstemp(suffix='.js')
            with os.fdopen(tmp_fd, 'w', encoding='utf-8') as f:
                f.write(code)
            try:
                verify = subprocess.run(['node', '--check', tmp_path],
                    capture_output=True, text=True, timeout=10)
                os.unlink(tmp_path)
                if verify.returncode == 0:
                    break
                brief_error = (verify.stderr or verify.stdout or '')[-500:]
            except Exception:
                os.unlink(tmp_path)
                break

            if attempt < 2:
                fix_prompt = f"{prompt}\n\n---\n以上脚本有 JavaScript 语法错误，请修正后重新输出完整代码：\n{brief_error}"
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
                # AI 自动改进 Prompt 模板
                if prompt_template_id:
                    try:
                        from models import PromptTemplate
                        import json
                        pt = PromptTemplate.query.get(int(prompt_template_id))
                        if pt:
                            improve_prompt = f"""原始 Prompt 模板：
{pt.content}

以上模板生成的 Playwright 脚本验证失败，错误信息：
{brief_error}

请分析原因，给出 1-2 条改进模板的简短建议。直接输出建议列表，每行一条。"""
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
                        print(f"[WARN] Playwright Prompt 模板优化失败: {e}")

        with open(file_path, 'w', encoding='utf-8') as f:
            f.write(code)

        record = PlaywrightScript(
            script_id=script_id,
            name=name,
            file_path=file_path,
            content=code,
            file_size=len(code),
            requirement=requirement,
            model_used=ai.model_name if hasattr(ai, 'model_name') else 'deepseek-v4-pro',
            generation_time=0,
            status='generated',
            browser=browser,
            headless=headless,
            viewport=f"{viewport.get('width', 1280)}x{viewport.get('height', 720)}",
            timeout=timeout,
            test_type=test_type,
            created_by=_uid()
        )
        db.session.add(record)
        db.session.commit()

        return jsonify({
            'success': True,
            'script_id': script_id,
            'name': name,
            'file_path': file_path,
            'content': code
        })

    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500


@playwright_bp.route('/list', methods=['GET'])
def list_scripts():
    """列出所有 Playwright 测试脚本"""
    keyword = request.args.get('keyword', '')
    q = PlaywrightScript.query
    if keyword:
        q = q.filter(PlaywrightScript.name.contains(keyword))
    records = q.order_by(PlaywrightScript.created_at.desc()).all()

    from models import User
    user_ids = set(r.created_by for r in records if r.created_by)
    user_map = {}
    if user_ids:
        for u in User.query.filter(User.id.in_(list(user_ids))).all():
            user_map[u.id] = u.username

    result = []
    for r in records:
        d = _serialize(r)
        d['created_by_name'] = user_map.get(r.created_by, '-')
        result.append(d)

    return jsonify({'success': True, 'scripts': result})


@playwright_bp.route('/<script_id>', methods=['GET'])
@login_required
def get_script(script_id):
    """获取单个脚本详情"""
    record = _record(script_id)
    if not record:
        return jsonify({'success': False, 'error': '脚本不存在'}), 404
    return jsonify({'success': True, 'record': _serialize(record)})


@playwright_bp.route('/<script_id>', methods=['DELETE'])
@login_required
def delete_script(script_id):
    """删除脚本"""
    record = _record(script_id)
    if not record:
        return jsonify({'success': False, 'error': '脚本不存在'}), 404
    if record.file_path and os.path.exists(record.file_path):
        os.remove(record.file_path)
    db.session.delete(record)
    db.session.commit()
    return jsonify({'success': True, 'message': '删除成功'})


@playwright_bp.route('/import', methods=['POST'])
@login_required
def import_script():
    """导入 Playwright 脚本"""
    try:
        data = request.get_json(force=True) or {}
    except Exception:
        data = {}
    name = data.get('name', f"imported_{datetime.now().strftime('%Y%m%d_%H%M%S')}")
    code = data.get('content') or data.get('code', '')
    browser = data.get('browser', 'chromium')
    headless = data.get('headless', True)
    timeout = data.get('timeout', 30000)
    test_type = data.get('test_type', 'ui')

    if not code:
        return jsonify({'success': False, 'error': '代码内容不能为空'}), 400

    script_id = str(uuid.uuid4())
    file_path = os.path.join(SCRIPTS_DIR, f"{name}.spec.js")

    with open(file_path, 'w', encoding='utf-8') as f:
        f.write(code)

    record = PlaywrightScript(
        script_id=script_id,
        name=name,
        file_path=file_path,
        content=code,
        file_size=len(code),
        status='generated',
        browser=browser,
        headless=headless,
        timeout=timeout,
        test_type=test_type,
        created_by=_uid()
    )
    db.session.add(record)
    db.session.commit()
    return jsonify({'success': True, 'script_id': script_id, 'file_path': file_path})


# ============================================================
# 脚本执行
# ============================================================

@playwright_bp.route('/parse-file', methods=['POST'])
@login_required
def parse_file():
    """解析上传的文件，提取文本内容"""
    from flask import request
    if 'file' not in request.files:
        return jsonify({'success': False, 'error': '未上传文件'}), 400
    f = request.files['file']
    if not f.filename:
        return jsonify({'success': False, 'error': '文件名为空'}), 400
    try:
        text = f.read()
        # Try UTF-8, fallback to GBK
        try:
            content = text.decode('utf-8')
        except Exception:
            content = text.decode('gbk', errors='replace')
        return jsonify({'success': True, 'content': content})
    except Exception as ex:
        return jsonify({'success': False, 'error': str(ex)}), 500

@playwright_bp.route('/execute', methods=['POST'])
@login_required
def execute_script():
    """
    执行 Playwright UI 测试
    支持：指定脚本 ID / 指定测试目录 / 指定 URL（快速验证）
    """
    try:
        data = request.get_json(force=True) or {}
    except Exception:
        data = {}

    script_id = data.get('script_id', '')
    test_url = data.get('url', '')
    browser = data.get('browser', 'chromium')
    headless = data.get('headless', True)
    viewport_str = data.get('viewport', '1280x720')
    timeout = data.get('timeout', 30000)
    test_type = data.get('test_type', 'ui')

    # 解析 viewport
    try:
        vw, vh = map(int, viewport_str.split('x'))
    except Exception:
        vw, vh = 1280, 720

    if not script_id and not test_url:
        return jsonify({'success': False, 'error': '请先生成脚本后再执行'}), 400

    record = _record(script_id) if script_id else None

    # 重名检查
    if script_id:
        dup = PlaywrightTask.query.filter_by(script_id=script_id).filter(PlaywrightTask.status.in_(['running', 'pending'])).first()
        if dup:
            return jsonify({'success': False, 'error': '该脚本已在执行中，请等待完成'}), 409

    script_path = record.file_path if record else None
    name = record.name if record else f"quick_test_{datetime.now().strftime('%H%M%S')}"

    exec_id = f"pw_{name}_{datetime.now().strftime('%H%M%S%f')}"

    _clean_old()
    with _exec_lock:
        _exec_store[exec_id] = {
            'status': 'running',
            'name': name,
            'browser': browser,
            'headless': headless,
            'viewport': viewport_str,
            'script': script_path,
            'script_id': script_id,
        }

    # 创建 PlaywrightTask（状态转换交给 start() 方法）
    try:
        task = PlaywrightTask(
            task_id=exec_id, task_name=name, script_id=script_id,
            progress=30, message='执行中...',
            browser=browser, headless=headless, viewport=viewport_str,
            timeout=timeout, test_type=test_type,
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
            elapsed = 0
            try:
                # 构建 Playwright 脚本
                if script_path and os.path.exists(script_path):
                    # 复制到 pw_tests 目录下执行（Playwright 只认项目内文件）
                    import shutil
                    test_file = os.path.join('/app/pw_tests', os.path.basename(script_path))
                    shutil.copy2(script_path, test_file)
                    # 独立脚本加 --no-sandbox 并用 node 执行
                    with open(test_file, 'r') as f:
                        content = f.read()
                    is_standalone = 'require(\'playwright\')' in content or 'require("playwright")' in content
                    if 'chromium.launch' in content or 'firefox.launch' in content or 'webkit.launch' in content:
                        content = re.sub(r'(\.launch\s*\(\s*\{)', r'\1\n    args: ["--no-sandbox", "--disable-setuid-sandbox", "--disable-dev-shm-usage"],', content)
                        with open(test_file, 'w') as f:
                            f.write(content)
                    if is_standalone:
                        cmd = ['node', os.path.basename(script_path)]
                    else:
                        cmd = ['npx', 'playwright', 'test', os.path.basename(script_path), '--reporter=list']
                else:
                    # 生成快速测试脚本
                    test_code = _build_quick_test(test_url, browser, headless, vw, vh, timeout)
                    tmp_path = os.path.join('/app/pw_tests', f"{exec_id}_temp.spec.js")
                    with open(tmp_path, 'w', encoding='utf-8') as f:
                        f.write(test_code)
                    cmd = ['npx', 'playwright', 'test', f"{exec_id}_temp.spec.js", '--reporter=list']

                # 执行
                proc = subprocess.Popen(
                    cmd,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    cwd='/app/pw_tests',
                    text=True
                )

                # Store proc for stop support
                with _exec_lock:
                    _exec_store[exec_id]['proc'] = proc

                try:
                    stdout, stderr = proc.communicate(timeout=600)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    stdout, stderr = proc.communicate()
                    elapsed = int(time.time() - start)
                    with _exec_lock:
                        _exec_store[exec_id]['status'] = 'timeout'
                        _exec_store[exec_id]['elapsed'] = elapsed
                        _exec_store[exec_id].pop('proc', None)
                    if record:
                        try:
                            task = PlaywrightTask.query.filter_by(task_id=exec_id).first()
                            if task:
                                task.mark_timeout()
                                task.progress = 100
                                task.message = '执行超时'
                                db.session.commit()
                        except Exception: pass
                    return

                elapsed = int(time.time() - start)
                summary = (stdout or '') + '\n' + (stderr or '')

                # 解析结果（用 \d+\s+ 前缀精确匹配，避免文件名/日志中误匹配）
                passed_m = re.search(r'(\d+)\s+passed', summary)
                failed_m = re.search(r'(\d+)\s+failed', summary)
                passed = int(passed_m.group(1)) if passed_m else 0
                failed = int(failed_m.group(1)) if failed_m else 0
                status = 'completed' if proc.returncode == 0 else ('failed' if failed > 0 else 'error')

                # 生成 HTML 报告
                report_path = os.path.join(RESULTS_DIR, f"{exec_id}_report.html")
                _write_html_report(report_path, name, browser, headless, vw, vh,
                                  proc.returncode, stdout or '', stderr or '', elapsed)

                with _exec_lock:
                    _exec_store[exec_id].update({
                        'status': status,
                        'returncode': proc.returncode,
                        'passed': passed,
                        'failed': failed,
                        'elapsed': elapsed,
                        'stdout': (stdout or '')[-3000:],
                        'stderr': (stderr or '')[-1000:],
                        'summary': summary[-2000:],
                        'report_path': report_path,
                        'browser': browser,
                        'headless': headless,
                        'viewport': viewport_str,
                    })
                    _exec_store[exec_id].pop('proc', None)

                # 更新 PlaywrightTask
                try:
                    task = PlaywrightTask.query.filter_by(task_id=exec_id).first()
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
                        task.last_result = summary[-500:]
                        task.last_run_at = datetime.now()
                        task.progress = 100
                        task.message = '执行完成'
                        db.session.commit()
                except Exception:
                    pass

            except subprocess.TimeoutExpired:
                elapsed = int(time.time() - start)
                with _exec_lock:
                    _exec_store[exec_id] = {'status': 'timeout', 'elapsed': elapsed}
                try:
                    task = PlaywrightTask.query.filter_by(task_id=exec_id).first()
                    if task:
                        task.mark_timeout()
                        task.progress = 100
                        task.message = '执行超时'
                        db.session.commit()
                except Exception:
                    pass

            except Exception as ex:
                elapsed = int(time.time() - start)
                with _exec_lock:
                    _exec_store[exec_id] = {'status': 'error', 'error': str(ex), 'elapsed': elapsed}
                try:
                    task = PlaywrightTask.query.filter_by(task_id=exec_id).first()
                    if task:
                        task.mark_error()
                        task.progress = 100
                        task.message = str(ex)[:200]
                        db.session.commit()
                except Exception:
                    pass

    threading.Thread(target=run, daemon=True).start()
    return jsonify({
        'success': True,
        'execution_id': exec_id,
        'message': '测试已开始执行'
    })


@playwright_bp.route('/result/<execution_id>', methods=['GET'])
@login_required
def get_result(execution_id):
    """获取执行结果"""
    with _exec_lock:
        item = {k: v for k, v in _exec_store.get(execution_id, {}).items() if not k.startswith('_') and k != 'proc'}
    if not item:
        return jsonify({'success': False, 'error': '执行记录不存在或已清理'}), 404
    return jsonify({'success': True, **item})


@playwright_bp.route('/status/<execution_id>', methods=['GET'])
@login_required
def get_status(execution_id):
    """查询执行状态"""
    with _exec_lock:
        item = _exec_store.get(execution_id, {})
    if not item:
        return jsonify({'success': False, 'error': '执行记录不存在'}), 404
    return jsonify({
        'success': True,
        'status': item.get('status'),
        'elapsed': item.get('elapsed'),
        'passed': item.get('passed'),
        'failed': item.get('failed')
    })




@playwright_bp.route('/stop/<execution_id>', methods=['POST'])
@login_required
def stop_script(execution_id):
    """停止执行中的 Playwright 测试"""
    with _exec_lock:
        item = _exec_store.get(execution_id, {})
    proc = item.get('proc')
    if not proc:
        return jsonify({'success': False, 'error': '执行任务不存在或已结束'}), 404
    try:
        proc.terminate()
        time.sleep(1)
        if proc.poll() is None:
            proc.kill()
        with _exec_lock:
            if execution_id in _exec_store:
                _exec_store[execution_id]['status'] = 'stopped'
                _exec_store[execution_id].pop('proc', None)
                sid = _exec_store[execution_id].get('script_id')
        if sid:
            try:
                task = PlaywrightTask.query.filter_by(task_id=execution_id).first()
                if task:
                    task.cancel()
                    task.progress = 100
                    task.message = '用户手动停止'
                    db.session.commit()
            except Exception: pass
        db.session.commit()
        return jsonify({'success': True, 'message': '测试已停止'})
    except Exception as ex:
        return jsonify({'success': False, 'error': str(ex)}), 500

# ============================================================
# 辅助函数
# ============================================================

def _build_quick_test(url, browser, headless, width, height, timeout):
    """生成快速测试脚本（无指定脚本时使用）"""
    return f'''const {{ test, expect }} = require('@playwright/test');

test('page load test', async ({{ page }}) => {{
  await page.setViewportSize({{ width: {width}, height: {height} }});
  await page.goto('{url}', {{ timeout: {timeout} }});
  await page.waitForLoadState('networkidle');
  console.log('Page title:', await page.title());
  console.log('Page URL:', page.url());
}});

test('page navigation test', async ({{ page }}) => {{
  await page.setViewportSize({{ width: {width}, height: {height} }});
  await page.goto('{url}', {{ timeout: {timeout} }});
  await page.waitForLoadState('domcontentloaded');
  expect(await page.title()).toBeTruthy();
}});
'''


def _write_html_report(path, name, browser, headless, width, height,
                       returncode, stdout, stderr, elapsed):
    """生成 HTML 测试报告"""
    status_color = '#27ae60' if returncode == 0 else '#e74c3c'
    status_text = 'PASSED' if returncode == 0 else 'FAILED'

    html = f'''<!DOCTYPE html>
<html lang="zh">
<head>
<meta charset="utf-8">
<title>Playwright 测试报告 - {name}</title>
<style>
body {{ font-family: -apple-system, sans-serif; margin: 40px; background: #f5f6fa; }}
h1 {{ color: #2c3e50; }}
.status {{ display: inline-block; padding: 6px 16px; border-radius: 4px;
          background: {status_color}; color: white; font-weight: bold; }}
.info {{ background: white; padding: 16px; border-radius: 8px; margin: 16px 0;
         box-shadow: 0 2px 4px rgba(0,0,0,0.1); }}
.info table {{ width: 100%; border-collapse: collapse; }}
.info td {{ padding: 6px 12px; border-bottom: 1px solid #eee; }}
.info td:first-child {{ color: #7f8c8d; width: 140px; }}
pre {{ background: #2c3e50; color: #ecf0f1; padding: 16px; border-radius: 8px;
       overflow-x: auto; max-height: 400px; font-size: 13px; }}
.label {{ color: #7f8c8d; margin-top: 16px; font-weight: 500; }}
</style>
</head>
<body>
<h1>Playwright UI 测试报告</h1>
<div class="info">
<table>
<tr><td>测试名称</td><td>{name}</td></tr>
<tr><td>浏览器</td><td>{browser}</td></tr>
<tr><td>视口</td><td>{width}x{height}</td></tr>
<tr><td>Headless</td><td>{headless}</td></tr>
<tr><td>执行时间</td><td>{elapsed} 秒</td></tr>
<tr><td>状态</td><td><span class="status">{status_text}</span></td></tr>
</table>
</div>
<div class="label">标准输出</div>
<pre>{_escape(stdout)}</pre>
<div class="label">错误输出</div>
<pre>{_escape(stderr)}</pre>
</body>
</html>'''

    with open(path, 'w', encoding='utf-8') as f:
        f.write(html)


def _escape(s):
    return (s or '').replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')


# ============================================================
# 批量执行
# ============================================================


def _run_test_file(record, browser, headless, vw, vh, timeout, batch=None, created_by=None):
    """执行单个 Playwright 脚本（完全独立的 shell 进程）"""
    script_path = record.file_path
    name = record.name
    script_id = record.script_id
    exec_id = f"pw_{name}_{datetime.now().strftime('%H%M%S%f')}"
    start = time.time()

    # 预先创建 PlaywrightTask，确保批量执行生成的报告能在报告管理中展示
    try:
        task = PlaywrightTask(
            task_id=exec_id, task_name=name, script_id=script_id,
            progress=30, message='执行中...',
            browser=browser, headless=headless, viewport=f"{vw}x{vh}",
            timeout=timeout, created_by=created_by
        )
        task.start()
        db.session.add(task)
        db.session.commit()
    except Exception as create_err:
        db.session.rollback()
        print(f'[WARN] Playwright batch task create failed: {create_err}')

    import shutil, tempfile
    target_dir = '/app/pw_tests'
    os.makedirs(target_dir, exist_ok=True)
    config_file = os.path.join(target_dir, 'playwright.config.js')
    if not os.path.exists(config_file):
        with open(config_file, 'w') as f:
            f.write("""const { defineConfig } = require('@playwright/test');
module.exports = defineConfig({
  use: {
    headless: true,
    launchOptions: { args: ['--no-sandbox', '--disable-setuid-sandbox', '--disable-dev-shm-usage'] }
  }
});
""")
    suffix = datetime.now().strftime('%f')
    base = os.path.basename(script_path)
    unique_name = base.replace('.spec.js', f'_{suffix}.spec.js')
    test_file = os.path.join(target_dir, unique_name)
    shutil.copy2(script_path, test_file)

    # 独立脚本（非 @playwright/test 格式）加 --no-sandbox
    with open(test_file, 'r') as f:
        content = f.read()
    is_standalone = 'require(\'playwright\')' in content or 'require("playwright")' in content
    if 'chromium.launch' in content or 'firefox.launch' in content or 'webkit.launch' in content:
        content = re.sub(r'(\.launch\s*\(\s*\{)', r'\1\n    args: ["--no-sandbox", "--disable-setuid-sandbox", "--disable-dev-shm-usage"],', content)
        with open(test_file, 'w') as f:
            f.write(content)

    timeout_seconds = max(1, int(timeout / 1000))  # ms → sec, subprocess.run expects seconds
    try:
        if is_standalone:
            result = subprocess.run(
                ['node', unique_name], capture_output=True, text=True,
                cwd=target_dir, timeout=timeout_seconds)
        else:
            result = subprocess.run(
                ['npx', 'playwright', 'test', unique_name, '--reporter=list', '--workers=1'],
                capture_output=True, text=True, cwd=target_dir, timeout=timeout_seconds)
        elapsed = int(time.time() - start)
        stdout, stderr = result.stdout or '', result.stderr or ''
        summary = stdout + '\n' + stderr
        passed_m = re.search(r'(\d+)\s+passed', summary)
        failed_m = re.search(r'(\d+)\s+failed', summary)
        passed = int(passed_m.group(1)) if passed_m else 0
        failed = int(failed_m.group(1)) if failed_m else 0
        status = 'completed' if result.returncode == 0 else ('failed' if failed > 0 else 'error')

        report_path = os.path.join(RESULTS_DIR, f"{exec_id}_report.html")
        _write_html_report(report_path, name, browser, headless, vw, vh,
                           result.returncode, stdout, stderr, elapsed)

        # 更新 PlaywrightTask
        try:
            task = PlaywrightTask.query.filter_by(task_id=exec_id).first()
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
                task.last_result = summary[-500:]
                task.last_run_at = datetime.now()
                task.progress = 100
                task.message = '执行完成' if status == 'completed' else '执行失败'
                db.session.commit()
        except Exception: pass

        # 写入内存 store，使 /result/<exec_id> 也可查询批量执行的子任务结果
        _clean_old()
        with _exec_lock:
            _exec_store[exec_id] = {
                'status': status, 'name': name, 'script_id': script_id,
                'passed': passed, 'failed': failed, 'elapsed': elapsed,
                'report_path': report_path, 'summary': summary[-2000:],
            }

        return {'status': status, 'script_id': script_id, 'name': name,
                'report_path': report_path, 'elapsed': elapsed,
                'passed': passed, 'failed': failed, 'error': None}
    except subprocess.TimeoutExpired:
        _clean_old()
        with _exec_lock:
            _exec_store[exec_id] = {'status': 'timeout', 'name': name, 'script_id': script_id, 'error': '执行超时'}
        try:
            task = PlaywrightTask.query.filter_by(task_id=exec_id).first()
            if task:
                task.mark_timeout()
                task.progress = 100
                task.message = '执行超时'
                db.session.commit()
        except Exception: pass
        return {'status': 'timeout', 'script_id': script_id, 'name': name, 'error': '执行超时'}
    except Exception as ex:
        _clean_old()
        with _exec_lock:
            _exec_store[exec_id] = {'status': 'error', 'name': name, 'script_id': script_id, 'error': str(ex)[:200]}
        try:
            task = PlaywrightTask.query.filter_by(task_id=exec_id).first()
            if task:
                task.mark_error()
                task.progress = 100
                task.message = str(ex)[:200]
                db.session.commit()
        except Exception: pass
        return {'status': 'error', 'script_id': script_id, 'name': name, 'error': str(ex)}
    finally:
        if os.path.exists(test_file):
            try:
                os.remove(test_file)
            except Exception:
                pass


@playwright_bp.route('/batch-execute', methods=['POST'])
@login_required
def batch_execute_scripts():
    """批量串行执行（DB 持久化）"""
    try:
        data = request.get_json(force=True) or {}
    except Exception:
        data = {}

    script_ids = data.get('script_ids', [])
    if not script_ids or not isinstance(script_ids, list):
        return jsonify({'success': False, 'error': '请提供要执行的脚本ID列表'}), 400

    batch_id = f"batch_{datetime.now().strftime('%H%M%S%f')}"
    flask_app = current_app._get_current_object()
    user_id = _uid()
    params = {
        'browser': data.get('browser', 'chromium'),
        'headless': data.get('headless', True),
        'vw': 1280, 'vh': 720,
        'timeout': data.get('timeout', 300000)
    }

    from models import BatchJob
    import json as _json
    job = BatchJob(
        id=batch_id, status='running', total=len(script_ids), current=0,
        scripts_json=_json.dumps(script_ids), results_json=_json.dumps([]),
        created_by=user_id)
    db.session.add(job)
    db.session.commit()

    threading.Thread(target=_playwright_run_batch_job, args=(batch_id, flask_app, params), daemon=True).start()
    return jsonify({'success': True, 'batch_id': batch_id, 'total': len(script_ids)})


def _playwright_run_batch_job(batch_id, flask_app, params):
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
            record = _record(sid)
            if not record or not record.file_path or not os.path.exists(record.file_path):
                result = {'status': 'error', 'script_id': sid, 'error': '脚本文件不存在'}
            else:
                result = _run_test_file(record, params['browser'], params['headless'], params['vw'], params['vh'], params['timeout'], created_by=job.created_by)
            results.append(result)
            job.current += 1
            job.results_json = _json.dumps(results)
            job.last_heartbeat = datetime.now()
            db.session.commit()


@playwright_bp.route('/batch-result/<batch_id>', methods=['GET'])
@login_required
def batch_result(batch_id):
    """从 DB 读取批量执行进度"""
    flask_app = current_app._get_current_object()
    with flask_app.app_context():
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


@playwright_bp.route('/batch-stop/<batch_id>', methods=['POST'])
@login_required
def batch_stop(batch_id):
    """停止批量执行"""
    flask_app = current_app._get_current_object()
    with flask_app.app_context():
        from models import BatchJob
        job = db.session.get(BatchJob, batch_id)
        if not job:
            return jsonify({'success': False, 'error': '批量任务不存在'}), 404
        if job.status != 'running':
            return jsonify({'success': False, 'error': f'状态是{job.status}'}), 400
        job.cancel()
        db.session.commit()
        return jsonify({'success': True, 'message': '批量任务已停止'})


@playwright_bp.route('/batch-list', methods=['GET'])
@login_required
def batch_list():
    """列出所有 Playwright 批量任务（最近 50 条）"""
    from models import BatchJob
    import json as _json
    jobs = BatchJob.query.filter(
        (BatchJob.id.like('batch_%')) | (BatchJob.id.like('playwright_gen_%')),
        BatchJob.created_by == _uid()
    ).order_by(BatchJob.created_at.desc()).limit(50).all()
    return jsonify({
        'success': True, 'items': [{
            'batch_id': j.id,
            'name': j.name,
            'status': j.status,
            'total': j.total,
            'current': j.current,
            'results': _json.loads(j.results_json or '[]'),
            'last_heartbeat': j.last_heartbeat.isoformat() if j.last_heartbeat else None,
            'created_at': j.created_at.isoformat() if j.created_at else None
        } for j in jobs]
    })


@playwright_bp.route('/batch-generate', methods=['POST'])
@login_required
def batch_generate():
    """批量生成 Playwright 脚本（DB 持久化）"""
    data = request.get_json() or {}
    requirements = data.get('requirements', [])
    name = data.get('name', f"批量生成_{datetime.now().strftime('%m%d %H:%M')}")
    if not requirements or not isinstance(requirements, list):
        return jsonify({'success': False, 'error': '请提供需求列表（1~50条）'}), 400
    if len(requirements) > 50:
        return jsonify({'success': False, 'error': '最多支持50条'}), 400

    batch_id = f"playwright_gen_{datetime.now().strftime('%H%M%S%f')}"
    flask_app = current_app._get_current_object()
    import json as _json
    from models import BatchJob
    job = BatchJob(
        id=batch_id, name=name, status='running', total=len(requirements), current=0,
        scripts_json=_json.dumps(requirements), results_json=_json.dumps([]),
        created_by=_uid())
    db.session.add(job)
    db.session.commit()

    threading.Thread(target=_playwright_gen_job, args=(batch_id, flask_app), daemon=True).start()
    return jsonify({'success': True, 'batch_id': batch_id, 'total': len(requirements), 'name': name})


def _playwright_gen_job(batch_id, flask_app):
    """后台线程：逐个生成 Playwright 脚本"""
    import json as _json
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
                ai_result, raw_prompt, raw_resp = _gen_single_playwright_script(req, flask_app)
                result = ai_result
                try:
                    ai_log = AiResponseLog(
                        platform='playwright', req_type='batch_generate',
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
                result = {'status': 'error', 'error': str(gen_err)}
            results.append(result)

            job.current += 1
            job.results_json = _json.dumps(results)
            job.last_heartbeat = datetime.now()
            db.session.commit()


def _gen_single_playwright_script(req, flask_app):
    """生成单个 Playwright 脚本，返回 (dict, prompt, raw_response)"""
    req_name = req.get('name', f"pw_script_{datetime.now().strftime('%H%M%S%f')}")
    req_requirement = req.get('requirement', '')

    if not req_requirement:
        return {'name': req_name, 'status': 'failed', 'error': '需求为空'}, '', ''

    with flask_app.app_context():
        try:
            from services.ai_service import AIService
            ai = AIService.create()
            script_id = str(uuid.uuid4())
            file_path = os.path.join(SCRIPTS_DIR, f"{req_name}.spec.js")

            # 检查重名
            if os.path.exists(file_path):
                return {'name': req_name, 'status': 'failed', 'error': '同名脚本已存在'}, '', ''

            # 构建 prompt
            prompt = (
                "你是一位 Playwright 自动化测试专家，请根据以下测试需求，生成一个完整的 JavaScript Playwright 测试脚本。\n\n"
                "## 测试需求\n" + req_requirement + "\n\n"
                "## Playwright 测试要求\n"
                "1. 使用 `page.goto()` 打开目标页面\n"
                "2. 优先使用 `getByRole`、`getByText`、`locator()` 语义化定位\n"
                "3. 使用 `locator.click()`, `locator.fill()` 等交互\n"
                "4. 使用 `expect(locator).toBeVisible()`, `toHaveText()` 等断言\n"
                "5. 使用 `page.waitForLoadState('networkidle')` 等待页面加载\n\n"
                "## 执行环境\n"
                "- Node.js 20 + @playwright/test（已安装）\n"
                "- 执行命令：`npx playwright test xxx.spec.js`\n"
                "- 浏览器：chromium（headless=true）\n\n"
                "## 格式要求\n"
                "1. 使用 CommonJS：`const { test, expect } = require('@playwright/test');\n"
                "2. 每个测试用 `test('描述', async ({ page }) => { ... })` 定义\n"
                "3. 不要手动管理浏览器\n"
                "4. 只输出 JavaScript 代码，不要 markdown 包裹\n"
            )

            raw = ai.generate_text(prompt)
            if isinstance(raw, dict):
                code = raw.get('content', '') or raw.get('text', '')
            elif isinstance(raw, str):
                code = raw
            else:
                code = ''
            code = re.sub(r'^```(?:javascript|js)?\s*', '', code, flags=re.MULTILINE).strip()
            code = re.sub(r'```\s*$', '', code, flags=re.MULTILINE).strip()

            if not code or len(code) < 20:
                return {'name': req_name, 'status': 'failed', 'error': 'AI 未返回有效代码'}, prompt, raw if isinstance(raw, str) else ''

            # 写入文件
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(code)

            # 保存到数据库
            record = PlaywrightScript(
                script_id=script_id,
                name=req_name,
                file_path=file_path,
                content=code,
                requirement=req_requirement,
                created_by=_uid(),
                status='generated'
            )
            db.session.add(record)
            db.session.commit()

            return {'name': req_name, 'status': 'success', 'script_id': script_id, 'file_path': file_path}, prompt, code
        except Exception as e:
            return {'name': req_name, 'status': 'failed', 'error': str(e)}, '', ''

# ============================================================
# Jenkins 集成 API
# ============================================================
import requests as _requests

_playwright_store = _exec_store  # 复用现有 store

@playwright_bp.route('/jenkins/execute', methods=['POST'])
@login_required
def jenkins_execute_playwright():
    """Jenkins 集成：执行 Playwright 脚本（支持 script_id 或 script_name）"""
    data = request.get_json() or {}
    script_id = data.get('script_id', '').strip()
    script_name = data.get('script_name', '').strip()
    callback_url = data.get('callback_url', '')

    if not script_id and script_name:
        from models import PlaywrightScript
        rec = PlaywrightScript.query.filter_by(name=script_name).order_by(PlaywrightScript.created_at.desc()).first()
        if not rec:
            rec = PlaywrightScript.query.filter(PlaywrightScript.name.like(f'{script_name}%')).order_by(PlaywrightScript.created_at.desc()).first()
        if rec:
            script_id = rec.script_id

    if not script_id:
        return jsonify({'success': False, 'error': '请提供 script_id 或 script_name'}), 400

    record = PlaywrightScript.query.filter_by(script_id=script_id).first()
    if not record or not record.file_path or not os.path.exists(record.file_path):
        return jsonify({'success': False, 'error': '脚本不存在'}), 404

    # 重名检查：清理超过 15 分钟未更新的僵死任务
    if script_id:
        stale_threshold = datetime.now() - timedelta(minutes=15)
        # NOTE: Batch cleanup bypasses state machine by necessity (stale tasks may be stuck in any state)
        PlaywrightTask.query.filter(
            PlaywrightTask.script_id == script_id,
            PlaywrightTask.status.in_(['running', 'pending']),
            PlaywrightTask.updated_at < stale_threshold
        ).update({'status': 'timeout', 'progress': 100, 'message': '任务超时/僵死，已被清理'}, synchronize_session=False)
        try:
            db.session.commit()
        except Exception:
            db.session.rollback()

        dup = PlaywrightTask.query.filter_by(script_id=script_id).filter(PlaywrightTask.status.in_(['running', 'pending'])).first()
        if dup:
            return jsonify({'success': False, 'error': '该脚本已在执行中，请等待完成'}), 409

    execution_id = f"{record.name}_{script_id}_{datetime.now().strftime('%H%M%S%f')}"

    # 创建 PlaywrightTask
    try:
        task = PlaywrightTask(
            task_id=execution_id, task_name=record.name, script_id=script_id,
            progress=30, message='执行中...',
            created_by=_uid()
        )
        task.start()
        db.session.add(task)
        db.session.commit()
    except Exception:
        db.session.rollback()

    _playwright_store[execution_id] = {
        'execution_id': execution_id, 'script_id': script_id, 'status': 'pending',
        'message': '准备执行...', 'progress': 0
    }

    flask_app = current_app._get_current_object()
    threading.Thread(
        target=_run_playwright_bg,
        args=(execution_id, script_id, record.file_path, record.name, flask_app),
        daemon=True
    ).start()

    if callback_url:
        threading.Thread(
            target=_playwright_callback_poll,
            args=(execution_id, callback_url, flask_app),
            daemon=True
        ).start()
        return jsonify({'success': True, 'execution_id': execution_id, 'status': 'received', 'message': '已提交，执行完成后回调通知'})

    return jsonify({'success': True, 'execution_id': execution_id, 'status': 'received'})


def _run_playwright_bg(execution_id, script_id, file_path, script_name, flask_app):
    """后台执行 Playwright 测试（线程安全 + 异常时持久化状态）"""
    start_time = time.time()
    with flask_app.app_context():
        # 强制新建数据库会话，避免与主请求线程共用连接导致 Packet sequence 错误
        db.session.remove()

        def _update_task(status, progress, message, last_result=None, duration=None):
            try:
                task = PlaywrightTask.query.filter_by(task_id=execution_id).first()
                if task:
                    # Dispatch to state transition method
                    if status == 'running':
                        task.start()
                    elif status == 'completed':
                        task.complete()
                    elif status == 'failed':
                        task.fail()
                    elif status == 'error':
                        task.mark_error()
                    elif status == 'timeout':
                        task.mark_timeout()
                    elif status == 'stopped':
                        task.cancel()
                    task.progress = progress
                    task.message = message
                    if last_result is not None:
                        task.last_result = last_result
                    if duration is not None:
                        task.duration = duration
                    task.last_run_at = datetime.now()
                    db.session.commit()
            except Exception as db_err:
                db.session.rollback()
                print(f'[WARN] Playwright task {execution_id} DB update failed: {db_err}')

        _playwright_store[execution_id]['status'] = 'running'
        _playwright_store[execution_id]['message'] = '执行中...'
        _playwright_store[execution_id]['progress'] = 30
        _update_task('running', 30, '执行中...')

        try:
            import subprocess as sp
            import shutil
            os.makedirs('/app/pw_tests', exist_ok=True)
            test_file = os.path.join('/app/pw_tests', os.path.basename(file_path))
            shutil.copy2(file_path, test_file)
            cmd = ['npx', 'playwright', 'test', os.path.basename(file_path), '--reporter=list']
            proc = sp.run(cmd, capture_output=True, text=True, timeout=600, cwd='/app/pw_tests')
            elapsed = int(time.time() - start_time)
            status = 'completed' if proc.returncode == 0 else 'failed'
            stdout_tail = (proc.stdout or '')[-5000:]
            _playwright_store[execution_id]['status'] = status
            _playwright_store[execution_id]['stdout'] = stdout_tail
            _playwright_store[execution_id]['progress'] = 100
            _playwright_store[execution_id]['message'] = '测试完成'
            _update_task(status, 100, '测试完成', last_result=(proc.stdout or '')[:10000], duration=elapsed)
            print(f'[INFO] Playwright {execution_id} finished: {status}, elapsed={elapsed}s')
        except Exception as e:
            elapsed = int(time.time() - start_time)
            err_msg = str(e)
            _playwright_store[execution_id]['status'] = 'error'
            _playwright_store[execution_id]['stdout'] = err_msg[:5000]
            _playwright_store[execution_id]['progress'] = 100
            _playwright_store[execution_id]['message'] = err_msg[:500]
            _update_task('error', 100, err_msg[:500], last_result=err_msg[:10000], duration=elapsed)
            print(f'[ERROR] Playwright {execution_id} failed: {err_msg}')


def _playwright_callback_poll(execution_id, callback_url, flask_app):
    """后台轮询 Playwright 状态，完成后回调"""
    with flask_app.app_context():
        for _ in range(120):
            time.sleep(5)
            task = _playwright_store.get(execution_id, {})
            status = task.get('status', 'pending')
            if status in ('completed', 'failed', 'error', 'stopped'):
                try:
                    _requests.post(callback_url, json={
                        'event': 'test_completed',
                        'execution_id': execution_id,
                        'status': status,
                        'stdout': task.get('stdout', '')[:2000],
                        'report_url': f'http://ai_playwright_backend:5000/api/report/download/{task.get("script_id", "")}',
                        'success': status == 'completed',
                    }, timeout=15)
                except Exception as e:
                    print(f'[WARN] Playwright Jenkins callback failed: {e}')
                break
