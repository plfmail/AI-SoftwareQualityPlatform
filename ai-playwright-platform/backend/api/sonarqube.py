"""
SonarQube 集成 API - Jenkins 主动推送模式

Jenkins 在 SonarQube 扫描完成后，调用 POST /api/sonarqube/trigger，
Playwright 后端据此触发 AI 生成白盒 pytest 测试用例。
"""
from flask import Blueprint, request, jsonify, g, current_app
import os, sys, uuid, threading, json as _json
from datetime import datetime

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from models import db, PytestScript, AiResponseLog, SonarQubeTask
from api.auth import login_required

sonarqube_bp = Blueprint('sonarqube', __name__)

_store = {}
_lock = threading.Lock()

MAX_FILE_COUNT = 50


def _validate_project_access(repo_path, project_key):
    """校验 Jenkins 推送的项目是否有访问权限（占位，后续接 SonarQube API 校验）"""
    if not repo_path or not project_key:
        return False, "缺少 repo_path 或 project_key"
    return True, None


#
# --------------- 核心触发接口 ---------------
#
@sonarqube_bp.route('/trigger', methods=['POST'])
def trigger_sonarqube():
    """
    Jenkins 主动推送 SonarQube 扫描结果，触发 AI 生成白盒 pytest 测试用例。

    请求体:
    {
        "repo_path": "/path/to/source/code",
        "project_key": "my-project",
        "changed_files": ["src/main.py", "src/utils.py"],
        "issues": [
            {
                "rule": "python:S1542",
                "severity": "MAJOR",
                "component": "src/main.py",
                "line": 42,
                "message": "Rename function to match regex"
            },
            ...
        ],
        "coverage_gap": {                      // 可选，覆盖率缺口
            "src/main.py": ["line 30-45", "line 80-90"]
        },
        "commit_hash": "abc123",               // 可选
        "branch": "main"                       // 可选
    }

    返回:
    {
        "success": true,
        "task_id": "sq_xxxxx",
        "message": "已接收 SonarQube 扫描结果，开始生成测试用例"
    }
    """
    data = request.get_json() or {}
    repo_path = data.get('repo_path', '')
    project_key = data.get('project_key', '')
    changed_files = data.get('changed_files', [])
    issues = data.get('issues', [])
    coverage_gap = data.get('coverage_gap', {})
    commit_hash = data.get('commit_hash', '')
    branch = data.get('branch', 'main')
    api_key = request.headers.get('X-API-Key', '')

    # 简单 API Key 校验（可配置）
    if api_key != 'jenkins-sonarqube-2026':
        return jsonify({'success': False, 'error': '无效的 API Key'}), 401

    # 参数校验
    if not repo_path or not project_key:
        return jsonify({'success': False, 'error': 'repo_path 和 project_key 为必填项'}), 400

    valid, err = _validate_project_access(repo_path, project_key)
    if not valid:
        return jsonify({'success': False, 'error': err}), 403

    # 变更文件过多时截断并提示
    truncated = False
    if changed_files and len(changed_files) > MAX_FILE_COUNT:
        truncated = True
        changed_files = changed_files[:MAX_FILE_COUNT]

    task_id = f"sq_{project_key}_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}"

    # 入库持久化
    try:
        record = SonarQubeTask(
            task_id=task_id,
            project_key=project_key,
            repo_path=repo_path,
            changed_files=_json.dumps(changed_files, ensure_ascii=False),
            issues_json=_json.dumps(issues, ensure_ascii=False),
            coverage_gap_json=_json.dumps(coverage_gap, ensure_ascii=False),
            commit_hash=commit_hash,
            branch=branch,
            status='received',
            created_by=None,
        )
        db.session.add(record)
        db.session.commit()
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': f'入库失败: {e}'}), 500

    # 异步生成测试用例
    flask_app = current_app._get_current_object()
    threading.Thread(target=_process_sonarqube, args=(task_id, flask_app), daemon=True).start()

    resp = {
        'success': True,
        'task_id': task_id,
        'changed_files_count': len(changed_files),
        'issues_count': len(issues),
        'message': '已接收 SonarQube 扫描结果，正在后台生成白盒测试用例',
    }
    if truncated:
        resp['warning'] = f'变更文件过多，已截断至前 {MAX_FILE_COUNT} 个'
    return jsonify(resp)


#
# --------------- 后台处理 ---------------
#
def _process_sonarqube(task_id, flask_app):
    """后台线程：扫描 issues → 按文件分组 → AI 生成 pytest → 入库"""
    with flask_app.app_context():
        record = db.session.get(SonarQubeTask, task_id)
        if not record:
            return

        try:
            record.status = 'processing'
            db.session.commit()

            issues = _json.loads(record.issues_json or '[]')
            changed_files = _json.loads(record.changed_files or '[]')
            coverage_gap = _json.loads(record.coverage_gap_json or '{}')

            generated = []
            # 按变更文件分组 issues
            file_issues = {}
            for iss in issues:
                comp = iss.get('component', '')
                # 只处理变更文件的 issue
                if comp in changed_files:
                    file_issues.setdefault(comp, []).append(iss)
                elif not changed_files:
                    # 未传入变更文件列表时，处理所有 issues
                    file_issues.setdefault(comp, []).append(iss)

            # 针对每个有问题的变更文件生成测试用例
            for file_path, file_issue_list in file_issues.items():
                script_name = _file_to_test_name(file_path)
                requirement = _build_requirement(
                    record.repo_path, file_path, file_issue_list,
                    coverage_gap.get(file_path, [])
                )

                try:
                    script_id = _generate_pytest_for_file(script_name, requirement, task_id)
                    generated.append({
                        'file': file_path,
                        'script_id': script_id,
                        'status': 'success' if script_id else 'failed',
                    })
                except Exception as e:
                    generated.append({
                        'file': file_path,
                        'script_id': None,
                        'status': 'failed',
                        'error': str(e),
                    })

            record.results_json = _json.dumps(generated, ensure_ascii=False)
            record.status = 'completed'
            record.processed_at = datetime.now()
            db.session.commit()
        except Exception as e:
            record.status = 'failed'
            record.error_message = str(e)
            db.session.commit()


def _file_to_test_name(file_path):
    """src/main.py → test_main_pytest"""
    base = os.path.splitext(os.path.basename(file_path))[0]
    return f"test_{base}_sonarqube"


def _build_requirement(repo_path, file_path, issues, gaps):
    """根据 SonarQube issues 和覆盖率缺口构建简洁需求"""
    parts = [f"被测文件：{os.path.join(repo_path, file_path)}"]

    if issues:
        parts.append(f"SonarQube 扫描结果：{len(issues)} 个问题")
        for i, iss in enumerate(issues[:10], 1):
            parts.append(f"  {i}. [{iss.get('severity','?')}] 行{iss.get('line','?')}: {iss.get('message','')}")

    if gaps:
        parts.append(f"覆盖率缺口：{'; '.join(gaps)}")

    return '\n'.join(parts)


def _generate_pytest_for_file(name, requirement, task_id):
    """调用 AI 生成单个文件的 pytest 脚本（简洁版 prompt）"""
    from services.ai_service import AIService

    ai = AIService.create()

    prompt = (
        f"根据更新的代码内容和 SonarQube 扫描结果，请生成关于该代码的白盒测试用例。\n\n"
        f"{requirement}\n\n"
        "输出一个完整的 Python pytest 测试脚本，只输出代码，不要 markdown 包裹。\n"
        "代码第一行必须是 # -*- coding: utf-8 -*-"
    )

    try:
        result = ai.generate_text(prompt)
        if isinstance(result, dict):
            code = result.get('content', '') or result.get('text', '')
        else:
            code = result

        import re
        code = re.sub(r'^```(?:python)?\s*', '', code, flags=re.MULTILINE).strip()
        code = re.sub(r'```\s*$', '', code, flags=re.MULTILINE).strip()

        if not code or len(code) < 20:
            return None

        script_id = str(uuid.uuid4())
        SCRIPTS_DIR = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            'storage', 'pytest_scripts'
        )
        os.makedirs(SCRIPTS_DIR, exist_ok=True)
        script_path = os.path.join(SCRIPTS_DIR, f"{name}.py")

        with open(script_path, 'w', encoding='utf-8') as f:
            f.write(code)

        record = PytestScript(
            script_id=script_id,
            name=name,
            script_path=script_path,
            content=code,
            requirement=requirement,
            status='generated',
            created_by=None,
        )
        db.session.add(record)
        db.session.commit()

        # AI 调用日志
        try:
            ai_log = AiResponseLog(
                platform='sonarqube',
                req_type='trigger',
                req_id=task_id,
                req_prompt=prompt,
                resp_content=code.encode('utf-8') if code else None,
                model=getattr(ai, 'model_name', None),
                script_name=name,
                status='success',
            )
            db.session.add(ai_log)
            db.session.commit()
        except Exception:
            db.session.rollback()

        return script_id
    except Exception:
        return None


#
# --------------- 查询接口 ---------------
#
@login_required
@sonarqube_bp.route('/status/<task_id>', methods=['GET'])
def status_sonarqube(task_id):
    """查询 SonarQube 任务状态"""
    record = db.session.get(SonarQubeTask, task_id)
    if not record:
        return jsonify({'success': False, 'error': '任务不存在'}), 404

    results = _json.loads(record.results_json or '[]')
    return jsonify({
        'success': True,
        'task_id': record.task_id,
        'project_key': record.project_key,
        'status': record.status,
        'changed_files_count': len(_json.loads(record.changed_files or '[]')),
        'issues_count': len(_json.loads(record.issues_json or '[]')),
        'generated_count': len([r for r in results if r.get('status') == 'success']),
        'failed_count': len([r for r in results if r.get('status') == 'failed']),
        'created_at': record.created_at.isoformat() if record.created_at else None,
        'processed_at': record.processed_at.isoformat() if record.processed_at else None,
        'error_message': record.error_message,
    })


@login_required
@sonarqube_bp.route('/result/<task_id>', methods=['GET'])
def result_sonarqube(task_id):
    """获取 SonarQube 任务结果详情"""
    record = db.session.get(SonarQubeTask, task_id)
    if not record:
        return jsonify({'success': False, 'error': '任务不存在'}), 404

    results = _json.loads(record.results_json or '[]')
    # 查询生成的 PytestScript 列表
    pytest_records = []
    for r in results:
        sid = r.get('script_id')
        if sid:
            ps = PytestScript.query.filter_by(script_id=sid).first()
            if ps:
                pytest_records.append({
                    'script_id': ps.script_id,
                    'name': ps.name,
                    'status': ps.status,
                    'script_path': ps.script_path,
                })

    return jsonify({
        'success': True,
        'task_id': record.task_id,
        'project_key': record.project_key,
        'repo_path': record.repo_path,
        'branch': record.branch,
        'commit_hash': record.commit_hash,
        'status': record.status,
        'changed_files': _json.loads(record.changed_files or '[]'),
        'issues_summary': {
            'total': len(_json.loads(record.issues_json or '[]')),
        },
        'results': results,
        'generated_scripts': pytest_records,
        'created_at': record.created_at.isoformat() if record.created_at else None,
        'processed_at': record.processed_at.isoformat() if record.processed_at else None,
        'error_message': record.error_message,
    })


@login_required
@sonarqube_bp.route('/history', methods=['GET'])
def history_sonarqube():
    """查询 SonarQube 触发历史"""
    project_key = request.args.get('project_key', '')
    limit = request.args.get('limit', 20, type=int)

    q = SonarQubeTask.query
    if project_key:
        q = q.filter(SonarQubeTask.project_key == project_key)
    tasks = q.order_by(SonarQubeTask.created_at.desc()).limit(min(limit, 100)).all()

    return jsonify({
        'success': True,
        'tasks': [{
            'task_id': t.task_id,
            'project_key': t.project_key,
            'status': t.status,
            'changed_files_count': len(_json.loads(t.changed_files or '[]')),
            'issues_count': len(_json.loads(t.issues_json or '[]')),
            'generated_count': len([r for r in _json.loads(t.results_json or '[]') if r.get('status') == 'success']),
            'created_at': t.created_at.isoformat() if t.created_at else None,
            'error_message': t.error_message,
        } for t in tasks],
    })
