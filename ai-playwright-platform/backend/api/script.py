"""
Playwright 脚本生成 API（/api/script）

提供 Playwright 自动化测试脚本的 AI 生成、导入、导出、批量生成、需求文件解析等能力。

注意：本文件服务于 ai-playwright-platform 项目，生成的脚本必须是 JavaScript Playwright
测试脚本（.spec.js），而不是 JMeter JMX 文件。
"""
import io
import csv
import re
import os
import sys
import uuid
import json as _json
import zipfile
import shutil
import subprocess
import pandas as pd
from datetime import datetime
from flask import (
    Blueprint, request, jsonify, g, Response, stream_with_context,
    current_app, send_file
)

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config import Config
from services.ai_service import AIService
from models import db, ScriptGenerationHistory, PlaywrightScript, PromptTemplate, BatchJob, AiResponseLog, User
from api.auth import login_required

# 与 playwright.py 保持一致，避免脚本路径不一致
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS_DIR = os.path.join(BASE_DIR, 'storage', 'playwright_scripts')
os.makedirs(SCRIPTS_DIR, exist_ok=True)

script_bp = Blueprint('script', __name__)

MAX_FILE_SIZE = 3 * 1024 * 1024  # 3MB


def _uid():
    """获取当前登录用户 ID"""
    try:
        return g.current_user.id
    except Exception:
        return None


def get_fresh_ai_service():
    """获取最新的 AI 服务实例"""
    return AIService.create()


def _detect_ui_steps(requirement_text):
    """估算需求中包含的 UI 操作步骤数。

    仅用于选择单/多步骤提示模板，不依赖外部服务。
    """
    if not requirement_text:
        return 1
    action_keywords = re.findall(
        r'\b(goto|click|fill|type|select|check|uncheck|hover|press|scroll|'
        r'drag|expect|waitFor|screenshot|reload|goBack|goForward|navigate|tap|'
        r'swipe|locator)\b',
        requirement_text,
        re.IGNORECASE
    )
    test_blocks = re.findall(r'\btest\s*[\(:]', requirement_text, re.IGNORECASE)
    return max(len(action_keywords), len(test_blocks)) or 1


def _get_prompt_template(step_count, prompt_template_id=None):
    """获取 Playwright 提示模板。优先使用数据库中的 PromptTemplate.content。"""
    if prompt_template_id:
        try:
            pt = PromptTemplate.query.get(prompt_template_id)
            if pt and pt.content:
                return pt.content
        except Exception:
            pass

    if step_count <= 1:
        return """你是一位 Playwright 自动化测试专家，请根据以下测试需求，生成一个完整的 JavaScript Playwright 测试脚本。

## 测试需求
{requirement}

## Playwright 测试要求
1. 使用 `const { test, expect } = require('@playwright/test');` 开头。
2. 每个测试用 `test('描述', async ({ page }) => { ... })` 定义。
3. 使用 `page.goto()` 打开目标页面。
4. 优先使用 `getByRole`、`getByText`、`locator()` 语义化定位。
5. 使用 `locator.click()`, `locator.fill()` 等交互。
6. 使用 `expect(locator).toBeVisible()`, `toHaveText()` 等断言。
7. 使用 `page.waitForLoadState('networkidle')` 等待页面加载。
8. 不要手动管理 browser/context；只使用 page。
9. 只输出 JavaScript 代码，不要 markdown 包裹。

## 执行环境
- Node.js 20 + @playwright/test（已安装）
- 执行命令：`npx playwright test xxx.spec.js`
- 浏览器：chromium（headless=true）

直接输出 JavaScript 代码："""

    return """你是一位 Playwright 自动化测试专家，请根据以下测试需求，生成一个完整的 JavaScript Playwright 测试脚本。

## 测试需求
{requirement}

## Playwright 测试要求
1. 使用 `const { test, expect } = require('@playwright/test');` 开头。
2. 需求中包含多个场景时，拆分为多个独立的 `test('描述', async ({ page }) => { ... })` 块。
3. 使用 `page.goto()` 打开页面。
4. 优先使用 `getByRole`、`getByText`、`locator()` 语义化定位。
5. 使用 `locator.click()`, `locator.fill()` 等交互。
6. 使用 `expect(locator).toBeVisible()`, `toHaveText()` 等断言。
7. 使用 `page.waitForLoadState('networkidle')` 等待页面加载。
8. 如果场景间需要共享数据，使用 test.beforeEach 或局部变量，不要手动管理浏览器。
9. 只输出 JavaScript 代码，不要 markdown 包裹。

## 执行环境
- Node.js 20 + @playwright/test（已安装）
- 执行命令：`npx playwright test xxx.spec.js`
- 浏览器：chromium（headless=true）

直接输出 JavaScript 代码："""


def _clean_playwright_code(code):
    """清理 AI 返回的 Playwright 代码：移除 markdown 包裹、保留有效代码。"""
    if not code:
        raise ValueError('AI 未返回有效代码')

    # 移除 markdown 代码块标记
    code = re.sub(r'^```(?:javascript|js)?\s*', '', code, flags=re.MULTILINE).strip()
    code = re.sub(r'```\s*$', '', code, flags=re.MULTILINE).strip()

    # 截掉有效代码之前的说明文字
    first_code = re.search(
        r'(?:const\s*\{\s*test|import\s*\{\s*test|test\s*\()',
        code,
        re.MULTILINE
    )
    if first_code:
        code = code[first_code.start():]

    # 简单有效性校验：必须包含 Playwright 测试特征
    if not re.search(
        r"require\(['\"]@playwright/test['\"]\)|import\s*\{[^}]*test\s*[,}]|test\s*\(",
        code
    ):
        raise ValueError('生成的代码不是有效的 Playwright 测试脚本，缺少 @playwright/test 引用或 test() 定义')

    return code.strip()


def _validate_playwright_syntax(code):
    """尝试用 node --check 校验语法。Node 不存在时静默跳过。"""
    import tempfile
    tmp_path = None
    try:
        with tempfile.NamedTemporaryFile('w', suffix='.js', delete=False, encoding='utf-8') as f:
            f.write(code)
            tmp_path = f.name
        proc = subprocess.run(
            ['node', '--check', tmp_path],
            capture_output=True, text=True, timeout=30
        )
        if proc.returncode != 0:
            raise ValueError(f'生成的脚本语法校验失败：{proc.stderr or proc.stdout}')
    except FileNotFoundError:
        # 环境中没有 Node，跳过语法校验
        pass
    except subprocess.TimeoutExpired:
        raise ValueError('脚本语法校验超时')
    finally:
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except Exception:
                pass


@script_bp.route('/generate', methods=['POST'])
@login_required
def generate_script():
    """AI 生成 Playwright 测试脚本（DB 持久化）"""
    try:
        data = request.get_json() or {}
    except Exception:
        data = {}

    requirement = (data.get('requirement') or '').strip()
    name = (data.get('name') or '').strip()
    if not name:
        name = f"pw_script_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    if not requirement:
        return jsonify({'success': False, 'error': '请提供测试需求描述'}), 400

    if PlaywrightScript.query.filter_by(name=name).first():
        return jsonify({'success': False, 'error': '有相同名称脚本存在，请修改脚本名称'}), 409

    # 可选参数
    browser = data.get('browser', 'chromium')
    headless = data.get('headless', True)
    viewport = data.get('viewport', '1280x720')
    if isinstance(viewport, dict):
        viewport = f"{viewport.get('width', 1280)}x{viewport.get('height', 720)}"
    timeout = data.get('timeout', 30000)
    test_type = data.get('test_type', 'ui')
    project_id = data.get('project_id')
    environment_id = data.get('environment_id')
    prompt_template_id = data.get('prompt_template_id')

    script_id = str(uuid.uuid4())
    start_time = datetime.now()

    try:
        ai = get_fresh_ai_service()
        model_used = 'unknown'
        if hasattr(ai, 'get_config_from_db'):
            model_used = ai.get_config_from_db().get('model', 'unknown')

        step_count = _detect_ui_steps(requirement)
        prompt_template = _get_prompt_template(step_count, prompt_template_id)
        prompt = prompt_template.replace('{requirement}', requirement)

        raw = ai.generate_text(prompt)
        if isinstance(raw, dict):
            code = raw.get('content', '') or raw.get('text', '')
        elif isinstance(raw, str):
            code = raw
        else:
            code = ''

        code = _clean_playwright_code(code)
        _validate_playwright_syntax(code)

        file_path = os.path.join(SCRIPTS_DIR, f"{name}_{script_id}.spec.js")
        with open(file_path, 'w', encoding='utf-8') as f:
            f.write(code)

        file_size = len(code.encode('utf-8'))
        elapsed_ms = int((datetime.now() - start_time).total_seconds() * 1000)

        history = ScriptGenerationHistory(
            script_id=script_id,
            name=f"{name}.spec.js",
            requirement=requirement[:255],
            model_used=model_used,
            file_size=file_size,
            generation_time=elapsed_ms,
            status='success'
        )
        db.session.add(history)

        record = PlaywrightScript(
            script_id=script_id,
            name=name,
            file_path=file_path,
            content=code,
            file_size=file_size,
            requirement=requirement,
            model_used=model_used,
            generation_time=elapsed_ms,
            status='generated',
            browser=browser,
            headless=headless,
            viewport=viewport,
            timeout=timeout,
            test_type=test_type,
            project_id=project_id,
            environment_id=environment_id,
            created_by=_uid()
        )
        db.session.add(record)
        db.session.commit()

        return jsonify({
            'success': True,
            'script_id': script_id,
            'name': name,
            'path': file_path,
            'content': code,
            'file_size': file_size,
            'generation_time': elapsed_ms,
            'model_used': model_used,
            'created_at': datetime.now().isoformat()
        })
    except Exception as e:
        db.session.rollback()
        try:
            fail_id = script_id if 'script_id' in locals() else str(uuid.uuid4())
            fail_name = f"{name}.spec.js" if 'name' in locals() else 'unknown.spec.js'
            fail_req = requirement[:255] if 'requirement' in locals() else ''
            history = ScriptGenerationHistory(
                script_id=fail_id,
                name=fail_name,
                requirement=fail_req,
                model_used='unknown',
                status='failed',
                error_message=str(e)[:2000]
            )
            db.session.add(history)
            db.session.commit()
        except Exception:
            pass
        return jsonify({'success': False, 'error': str(e)}), 500


@script_bp.route('/generate/stream', methods=['POST'])
@login_required
def generate_script_stream():
    """流式生成 Playwright 测试脚本"""
    try:
        data = request.get_json() or {}
    except Exception:
        data = {}

    requirement = (data.get('requirement') or '').strip()
    name = (data.get('name') or '').strip()
    if not name:
        name = f"pw_script_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    if not requirement:
        return jsonify({'success': False, 'error': '请提供测试需求描述'}), 400

    if PlaywrightScript.query.filter_by(name=name).first():
        return jsonify({'success': False, 'error': '有相同名称脚本存在，请修改脚本名称'}), 409

    browser = data.get('browser', 'chromium')
    headless = data.get('headless', True)
    viewport = data.get('viewport', '1280x720')
    if isinstance(viewport, dict):
        viewport = f"{viewport.get('width', 1280)}x{viewport.get('height', 720)}"
    timeout = data.get('timeout', 30000)
    test_type = data.get('test_type', 'ui')
    project_id = data.get('project_id')
    environment_id = data.get('environment_id')
    prompt_template_id = data.get('prompt_template_id')

    step_count = _detect_ui_steps(requirement)
    prompt_template = _get_prompt_template(step_count, prompt_template_id)
    prompt = prompt_template.replace('{requirement}', requirement)

    def generate():
        ai = get_fresh_ai_service()
        full_content = ''
        script_id = str(uuid.uuid4())
        start_time = datetime.now()
        model_used = 'unknown'
        if hasattr(ai, 'get_config_from_db'):
            model_used = ai.get_config_from_db().get('model', 'unknown')

        try:
            for chunk in ai.generate_text_stream(prompt):
                full_content += chunk
                yield f"data: {_json.dumps({'type': 'chunk', 'content': chunk}, ensure_ascii=False)}\n\n"

            yield f"data: {_json.dumps({'type': 'progress', 'stage': 'parsing'}, ensure_ascii=False)}\n\n"

            try:
                code = _clean_playwright_code(full_content)
                _validate_playwright_syntax(code)
            except ValueError as e:
                yield f"data: {_json.dumps({'type': 'error', 'error': str(e)}, ensure_ascii=False)}\n\n"
                return

            file_path = os.path.join(SCRIPTS_DIR, f"{name}_{script_id}.spec.js")
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(code)

            file_size = len(code.encode('utf-8'))
            elapsed_ms = int((datetime.now() - start_time).total_seconds() * 1000)

            history = ScriptGenerationHistory(
                script_id=script_id,
                name=f"{name}.spec.js",
                requirement=requirement[:255],
                model_used=model_used,
                file_size=file_size,
                generation_time=elapsed_ms,
                status='success'
            )
            db.session.add(history)

            record = PlaywrightScript(
                script_id=script_id,
                name=name,
                file_path=file_path,
                content=code,
                file_size=file_size,
                requirement=requirement,
                model_used=model_used,
                generation_time=elapsed_ms,
                status='generated',
                browser=browser,
                headless=headless,
                viewport=viewport,
                timeout=timeout,
                test_type=test_type,
                project_id=project_id,
                environment_id=environment_id,
                created_by=_uid()
            )
            db.session.add(record)
            db.session.commit()

            yield f"data: {_json.dumps({'type': 'progress', 'stage': 'saving'}, ensure_ascii=False)}\n\n"
            done_payload = {
                'type': 'done',
                'script_id': script_id,
                'name': name,
                'path': file_path,
                'content': code,
                'file_size': file_size,
                'generation_time': elapsed_ms,
                'model_used': model_used
            }
            yield f"data: {_json.dumps(done_payload, ensure_ascii=False)}\n\n"
        except Exception as e:
            db.session.rollback()
            yield f"data: {_json.dumps({'type': 'error', 'error': str(e)}, ensure_ascii=False)}\n\n"

    return Response(
        stream_with_context(generate()),
        mimetype='text/event-stream',
        headers={'Cache-Control': 'no-cache', 'X-Accel-Buffering': 'no'}
    )


@script_bp.route('/history', methods=['GET'])
def get_generation_history():
    """获取最近成功生成记录"""
    try:
        limit = request.args.get('limit', 10, type=int)
        history = ScriptGenerationHistory.query \
            .filter_by(status='success') \
            .order_by(ScriptGenerationHistory.created_at.desc()) \
            .limit(limit) \
            .all()
        return jsonify({
            'success': True,
            'history': [r.to_dict() for r in history],
            'total': len(history)
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@script_bp.route('/list', methods=['GET'])
def list_scripts():
    """获取脚本列表（支持模糊搜索，基于数据库元数据）"""
    try:
        keyword = request.args.get('keyword', '').strip()
        q = PlaywrightScript.query
        if keyword:
            q = q.filter(PlaywrightScript.name.contains(keyword))
        records = q.order_by(PlaywrightScript.created_at.desc()).all()

        user_ids = set(r.created_by for r in records if r.created_by)
        user_map = {}
        if user_ids:
            user_map = {u.id: u.username for u in User.query.filter(User.id.in_(list(user_ids))).all()}

        return jsonify({
            'success': True,
            'scripts': [{
                'script_id': r.script_id,
                'name': r.name,
                'path': r.file_path,
                'size': r.file_size or 0,
                'model_used': r.model_used or '未知',
                'browser': r.browser,
                'headless': r.headless,
                'viewport': r.viewport,
                'test_type': r.test_type,
                'created_by': r.created_by,
                'created_by_name': user_map.get(r.created_by, '-'),
                'created_at': r.created_at.isoformat() if r.created_at else None,
                'updated_at': r.updated_at.isoformat() if r.updated_at else None
            } for r in records],
            'total': len(records)
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@script_bp.route('/<script_id>', methods=['GET'])
def get_script(script_id):
    """获取脚本内容"""
    try:
        record = PlaywrightScript.query.filter_by(script_id=script_id).first()
        if not record:
            return jsonify({'success': False, 'error': '脚本不存在'}), 404
        content = record.content or ''
        if not content and record.file_path and os.path.exists(record.file_path):
            with open(record.file_path, 'r', encoding='utf-8') as f:
                content = f.read()
        return jsonify({'success': True, 'script_id': script_id, 'content': content})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@script_bp.route('/<script_id>', methods=['DELETE'])
@login_required
def delete_script(script_id):
    """删除脚本（文件 + 数据库记录）"""
    try:
        record = PlaywrightScript.query.filter_by(script_id=script_id).first()
        if not record:
            return jsonify({'success': False, 'error': '脚本不存在'}), 404
        if record.file_path and os.path.exists(record.file_path):
            os.remove(record.file_path)
        db.session.delete(record)
        db.session.commit()
        return jsonify({'success': True, 'message': '脚本已删除'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500


@script_bp.route('/import', methods=['POST'])
@login_required
def import_script():
    """导入 Playwright 脚本（支持 .spec.js 文件上传或代码内容粘贴）"""
    try:
        if 'file' in request.files:
            f = request.files['file']
            if not f.filename:
                return jsonify({'success': False, 'error': '请选择要上传的文件'}), 400
            if not f.filename.lower().endswith('.spec.js'):
                return jsonify({'success': False, 'error': '仅支持 .spec.js 格式的 Playwright 脚本文件'}), 400
            content = f.read().decode('utf-8')
            name = os.path.splitext(f.filename)[0]
        elif request.is_json:
            data = request.get_json() or {}
            content = data.get('content') or data.get('code', '')
            name = (data.get('name') or '').strip() or f"import_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
            if not content:
                return jsonify({'success': False, 'error': '脚本内容不能为空'}), 400
        else:
            return jsonify({'success': False, 'error': '请上传 .spec.js 文件或提供脚本内容'}), 400

        content = _clean_playwright_code(content)

        if PlaywrightScript.query.filter_by(name=name).first():
            return jsonify({'success': False, 'error': '有相同名称脚本存在，请修改脚本名称'}), 409

        script_id = str(uuid.uuid4())
        file_path = os.path.join(SCRIPTS_DIR, f"{name}_{script_id}.spec.js")
        with open(file_path, 'w', encoding='utf-8') as f:
            f.write(content)

        record = PlaywrightScript(
            script_id=script_id,
            name=name,
            file_path=file_path,
            content=content,
            file_size=len(content.encode('utf-8')),
            status='generated',
            created_by=_uid()
        )
        db.session.add(record)
        db.session.commit()

        return jsonify({
            'success': True,
            'message': '脚本导入成功',
            'script_id': script_id,
            'name': name,
            'path': file_path,
            'size': len(content.encode('utf-8')),
            'created_at': datetime.now().isoformat()
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': f'导入失败: {str(e)}'}), 500


@script_bp.route('/export/<script_id>', methods=['GET'])
def export_script(script_id):
    """导出单个脚本（返回下载）"""
    try:
        record = PlaywrightScript.query.filter_by(script_id=script_id).first()
        if not record or not record.file_path or not os.path.exists(record.file_path):
            return jsonify({'success': False, 'error': '脚本不存在'}), 404
        filename = os.path.basename(record.file_path)
        return send_file(record.file_path, as_attachment=True, download_name=filename, mimetype='text/javascript')
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@script_bp.route('/export/batch', methods=['POST'])
def export_scripts_batch():
    """批量导出脚本（打包为 zip）"""
    try:
        data = request.get_json() or {}
        script_ids = data.get('script_ids', [])

        records = PlaywrightScript.query.all() if not script_ids else PlaywrightScript.query.filter(PlaywrightScript.script_id.in_(script_ids)).all()

        if not records:
            return jsonify({'success': False, 'error': '没有可导出的脚本'}), 400

        zip_buffer = io.BytesIO()
        with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zf:
            for r in records:
                if r.file_path and os.path.exists(r.file_path):
                    zf.write(r.file_path, os.path.basename(r.file_path))

        zip_buffer.seek(0)
        return send_file(
            zip_buffer,
            mimetype='application/zip',
            as_attachment=True,
            download_name=f'playwright_scripts_{datetime.now().strftime("%Y%m%d_%H%M%S")}.zip'
        )
    except Exception as e:
        return jsonify({'success': False, 'error': f'批量导出失败: {str(e)}'}), 500


@script_bp.route('/parse-file', methods=['POST'])
@login_required
def parse_file():
    """解析上传的需求文件，提取文本内容"""
    try:
        if 'file' not in request.files:
            return jsonify({'success': False, 'error': '请上传文件'}), 400

        file = request.files['file']
        if not file.filename:
            return jsonify({'success': False, 'error': '文件名为空'}), 400

        ext = os.path.splitext(file.filename)[1].lower()
        raw = file.read()
        if len(raw) > MAX_FILE_SIZE:
            return jsonify({'success': False, 'error': '文件大小超过 3MB 限制'}), 400

        content = ''
        if ext in ('.xlsx', '.xltx', '.xltm'):
            buf = io.BytesIO(raw)
            dfs = pd.read_excel(buf, sheet_name=None, dtype_backend='numpy_nullable')
            for sheet_name, sheet_df in dfs.items():
                content += f'[Sheet: {sheet_name}]\n'
                content += '\t'.join(str(c) for c in sheet_df.columns) + '\n'
                for _, row in sheet_df.iterrows():
                    for val in row:
                        if pd.isna(val):
                            content += '\t'
                        elif isinstance(val, bool):
                            content += '是\t' if val else '否\t'
                        elif isinstance(val, (datetime, pd.Timestamp)):
                            content += val.isoformat() + '\t'
                        else:
                            content += f'{val}\t'
                    content += '\n'
                content += '\n'

        elif ext == '.csv':
            try:
                content = raw.decode('utf-8-sig')
            except UnicodeDecodeError:
                try:
                    content = raw.decode('gbk')
                except UnicodeDecodeError:
                    content = raw.decode('utf-8', errors='replace')
            try:
                lines = content.splitlines()
                if lines:
                    dialect = csv.Sniffer().sniff(lines[0], delimiters=',;\t')
                    if dialect.delimiter != ',':
                        reader = csv.reader(lines, delimiter=dialect.delimiter)
                        content = '\n'.join(','.join(row) for row in reader)
            except (csv.Error, IndexError):
                pass

        elif ext in ('.txt', '.md'):
            content = raw.decode('utf-8')

        else:
            return jsonify({'success': False, 'error': f'不支持的文件格式: {ext}'}), 400

        if not content.strip():
            return jsonify({'success': False, 'error': '文件内容为空'}), 400

        return jsonify({
            'success': True,
            'filename': file.filename,
            'content': content.strip(),
            'size': len(content)
        })
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({'success': False, 'error': '文件解析失败，请检查文件格式是否正确'}), 500


# ============================================================
# 批量脚本生成（DB 持久化）
# ============================================================

@script_bp.route('/batch-generate', methods=['POST'])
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

    batch_id = f"pw_gen_{datetime.now().strftime('%H%M%S%f')}"
    flask_app = current_app._get_current_object()
    user_id = _uid()

    job = BatchJob(
        id=batch_id, name=name, status='running', total=len(requirements), current=0,
        scripts_json=_json.dumps(requirements), results_json=_json.dumps([]),
        created_by=user_id)
    db.session.add(job)
    db.session.commit()

    threading.Thread(target=_pw_gen_dequeue_and_run, args=(batch_id, flask_app), daemon=True).start()
    return jsonify({'success': True, 'batch_id': batch_id, 'total': len(requirements), 'name': name})


@script_bp.route('/batch-list', methods=['GET'])
@login_required
def batch_list():
    """批量任务历史列表"""
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    pagination = BatchJob.query \
        .filter(BatchJob.id.like('pw_gen_%')) \
        .order_by(BatchJob.created_at.desc()) \
        .paginate(page=page, per_page=per_page, error_out=False)
    items = []
    for job in pagination.items:
        results = _json.loads(job.results_json or '[]')
        items.append({
            'batch_id': job.id,
            'name': job.name,
            'status': job.status,
            'total': job.total,
            'current': job.current,
            'success_count': sum(1 for r in results if r.get('status') == 'success'),
            'failed_count': sum(1 for r in results if r.get('status') == 'failed'),
            'created_by': job.created_by,
            'created_at': job.created_at.isoformat() if job.created_at else None,
            'last_heartbeat': job.last_heartbeat.isoformat() if job.last_heartbeat else None
        })
    return jsonify({
        'success': True,
        'items': items,
        'total': pagination.total,
        'pages': pagination.pages,
        'page': page
    })


@script_bp.route('/batch-result/<batch_id>', methods=['GET'])
@login_required
def batch_result(batch_id):
    """查询批量任务结果"""
    job = BatchJob.query.get(batch_id)
    if not job:
        return jsonify({'success': False, 'error': '任务不存在'}), 404
    if not job.id.startswith('pw_gen_'):
        return jsonify({'success': False, 'error': '非 Playwright 批量任务'}), 400
    results = _json.loads(job.results_json or '[]')
    return jsonify({
        'success': True,
        'batch_id': job.id,
        'name': job.name,
        'status': job.status,
        'total': job.total,
        'current': job.current,
        'results': results,
        'last_heartbeat': job.last_heartbeat.isoformat() if job.last_heartbeat else None,
        'created_at': job.created_at.isoformat() if job.created_at else None
    })


@script_bp.route('/batch-stop/<batch_id>', methods=['POST'])
@login_required
def batch_stop(batch_id):
    """停止批量任务"""
    job = BatchJob.query.get(batch_id)
    if not job:
        return jsonify({'success': False, 'error': '任务不存在'}), 404
    if not job.id.startswith('pw_gen_'):
        return jsonify({'success': False, 'error': '非 Playwright 批量任务'}), 400
    if job.status in ('completed', 'stopped'):
        return jsonify({'success': True, 'message': f'任务已是 {job.status} 状态'})
    try:
        job.cancel()
        db.session.commit()
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500
    return jsonify({'success': True, 'message': '任务已停止'})


def _pw_gen_dequeue_and_run(batch_id, flask_app):
    """后台线程：逐个从队列取需求生成脚本，每步写 DB"""
    with flask_app.app_context():
        while True:
            job = db.session.get(BatchJob, batch_id)
            if not job or job.status == 'stopped':
                break
            reqs = _json.loads(job.scripts_json or '[]')
            if job.current >= len(reqs):
                try:
                    job.complete()
                    db.session.commit()
                except Exception:
                    db.session.rollback()
                break

            req = reqs[job.current]
            result, prompt, raw = _pw_generate_single_req(req, job.created_by)

            # 记录 AI 调用日志
            try:
                ai_log = AiResponseLog(
                    platform='playwright_script',
                    req_type='batch_generate',
                    req_id=batch_id,
                    req_prompt=prompt,
                    resp_content=(raw or '').encode('utf-8') if raw else None,
                    model=None,
                    script_name=req.get('name', ''),
                    status='success' if result.get('status') == 'success' else 'failed',
                    error_message=result.get('error')
                )
                db.session.add(ai_log)
            except Exception as log_err:
                print(f'[WARN] AiResponseLog failed: {log_err}')

            results = _json.loads(job.results_json or '[]')
            results.append(result)
            job.current += 1
            job.results_json = _json.dumps(results)
            job.last_heartbeat = datetime.now()
            db.session.commit()


def _pw_generate_single_req(req, created_by=None):
    """在 flask_app 上下文中生成单个脚本，返回 (dict, prompt, raw_response)"""
    req_name = req.get('name', f"pw_script_{datetime.now().strftime('%H%M%S%f')}")
    req_requirement = req.get('requirement', '')

    if not req_requirement:
        return {'name': req_name, 'status': 'failed', 'error': '需求为空'}, '', ''

    try:
        ai = get_fresh_ai_service()
        model_used = 'unknown'
        if hasattr(ai, 'get_config_from_db'):
            model_used = ai.get_config_from_db().get('model', 'unknown')
        script_id = str(uuid.uuid4())
        start = datetime.now()

        step_count = _detect_ui_steps(req_requirement)
        prompt = _get_prompt_template(step_count).replace('{requirement}', req_requirement)

        raw = ai.generate_text(prompt)
        if isinstance(raw, dict):
            code = raw.get('content', '') or raw.get('text', '')
        elif isinstance(raw, str):
            code = raw
        else:
            code = ''

        code = _clean_playwright_code(code)
        _validate_playwright_syntax(code)

        file_path = os.path.join(SCRIPTS_DIR, f"{req_name}_{script_id}.spec.js")
        with open(file_path, 'w', encoding='utf-8') as f:
            f.write(code)
        file_size = len(code.encode('utf-8'))
        elapsed = int((datetime.now() - start).total_seconds() * 1000)

        history = ScriptGenerationHistory(
            script_id=script_id,
            name=f"{req_name}.spec.js",
            requirement=req_requirement[:255],
            model_used=model_used,
            file_size=file_size,
            generation_time=elapsed,
            status='success')
        db.session.add(history)

        record = PlaywrightScript(
            script_id=script_id,
            name=req_name,
            file_path=file_path,
            content=code,
            file_size=file_size,
            requirement=req_requirement,
            model_used=model_used,
            generation_time=elapsed,
            status='generated',
            created_by=created_by
        )
        db.session.add(record)
        db.session.commit()

        return {
            'name': req_name,
            'status': 'success',
            'script_id': script_id,
            'path': file_path,
            'file_size': file_size,
            'generation_time': elapsed
        }, prompt, raw if isinstance(raw, str) else ''
    except Exception as e:
        db.session.rollback()
        return {'name': req_name, 'status': 'failed', 'error': str(e)}, '', ''
