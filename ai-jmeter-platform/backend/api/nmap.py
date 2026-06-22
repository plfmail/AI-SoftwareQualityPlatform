from flask import Blueprint, request, jsonify, g, current_app
import os
import sys
import uuid
import re
import subprocess
import threading
import json
import time
from datetime import datetime

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from services.ai_service import AIService
from models import db, NmapScan, NmapScanReport, NmapApiReport, User, AiResponseLog, BatchJob, NmapTask
from config import Config
from api.auth import login_required

nmap_bp = Blueprint('nmap', __name__)

def _get_user_id():
    try:
        return g.current_user.id if g.current_user else None
    except Exception:
        return None

def get_config_value(key, default_value):
    return os.environ.get(key, default_value)

def get_fresh_ai_service():
    return AIService.create()

NMAP_SCRIPTS_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    'storage', 'nmap_scripts'
)

NMAP_RESULTS_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    'storage', 'nmap_results'
)

_scan_results_store = {}
_scan_store_lock = threading.Lock()

_MAX_RESULTS_STORE = 50

def _cleanup_output_files(output_prefix):
    for ext in ('.xml', '.nmap', '.gnmap'):
        fpath = f"{output_prefix}{ext}"
        if os.path.exists(fpath):
            os.remove(fpath)

def _cleanup_old_results():
    with _scan_store_lock:
        if len(_scan_results_store) > _MAX_RESULTS_STORE:
            non_running = [k for k, v in _scan_results_store.items() if v.get('status') != 'running']
            for k in non_running[:len(_scan_results_store) - _MAX_RESULTS_STORE]:
                _scan_results_store.pop(k, None)

# NSE 脚本安全白名单：允许 require 加载的 Nmap 标准库模块
_NSE_ALLOWED_MODULES = frozenset({
    'shortport', 'http', 'https', 'stdnse', 'sslcert', 'ssh2', 'smb',
    'nmap', 'comm', 'datafiles', 'dns', 'dnsbl', 'dnssd', 'ftp',
    'http-page', 'iax2', 'imap', 'ipOps', 'ipp', 'irc', 'iscsi',
    'json', 'ldap', 'match', 'mssql', 'mysql', 'natpmp', 'nbd',
    'ncp', 'ndmp', 'netbios', 'nrpc', 'omp2', 'openssl', 'ospf',
    'pcre', 'pop3', 'pppoe', 'proxy', 'rdp', 'redis', 'rmi',
    'rpcinfo', 'rsync', 'rtsp', 'sasl', 'sip', 'smbauth', 'smtp',
    'snmp', 'socks', 'srvs', 'ssh1', 'ssl', 'strict', 'string',
    'table', 'tab', 'target', 'tftp', 'tls', 'unittest', 'upnp',
    'url', 'uuid', 'vers', 'vnc', 'vulns', 'xmpp',
})

# NSE 脚本中禁止调用的危险 Lua 全局函数/模块
_DANGEROUS_PATTERNS = [
    # os.execute(...) — 直接命令执行
    (r'os\s*[\[\.]\s*[\'"]execute[\'"]\s*\]', 'os.execute'),
    (r'os\s*\.\s*execute\s*\(', 'os.execute'),
    # io.popen(...) — 管道命令执行
    (r'io\s*[\[\.]\s*[\'"]popen[\'"]\s*\]', 'io.popen'),
    (r'io\s*\.\s*popen\s*\(', 'io.popen'),
    # dofile(...) — 加载并执行外部 Lua 文件
    (r'dofile\s*\(', 'dofile'),
    # loadfile(...) — 加载外部文件为 chunk
    (r'loadfile\s*\(', 'loadfile'),
    # loadstring(...) / load(...) — 动态编译执行字符串代码
    (r'loadstring\s*\(', 'loadstring'),
    (r'load\s*\(', 'load'),
    # package.loadlib(...) — 加载任意 C 扩展库
    (r'package\s*[\[\.]\s*[\'"]loadlib[\'"]\s*\]', 'package.loadlib'),
    (r'package\s*\.\s*loadlib\s*\(', 'package.loadlib'),
    # os.remove / os.rename — 文件系统破坏
    (r'os\s*[\[\.]\s*[\'"](?:remove|rename)[\'"]\s*\]', 'os.remove/rename'),
    (r'os\s*\.\s*(?:remove|rename)\s*\(', 'os.remove/rename'),
    # io.open 写入模式（禁止以写模式打开文件）
    (r'io\s*\.\s*open\s*\([^)]*["\'][wa]', 'io.open(write mode)'),
]


def _validate_nse_safety(script_content):
    """对 NSE Lua 脚本做严格静态安全分析，阻断 RCE 攻击向量。

    检测项：
      1. 危险函数调用（os.execute / io.popen / dofile / loadfile / loadstring 等）
      2. require 仅允许 Nmap 标准库白名单模块
      3. 禁止的文本模式（如写模式打开文件）

    返回: (is_safe: bool, blocked_reason: str)
    """
    # 标准化：移除注释和字符串字面量中的干扰
    # 分两步：先检查原始脚本，再检查去注释版本
    def _strip_lua_comments(content):
        """移除 Lua 注释但不误删字符串内容。保守策略：仅移除整行 -- 注释。"""
        lines = []
        for line in content.split('\n'):
            # 移除行尾注释（简单启发式：-- 前不是字符串分隔符）
            stripped = line
            idx = stripped.find('--')
            if idx >= 0:
                # 粗略判断：如果 -- 不在引号内，则移除其后内容
                before = stripped[:idx]
                if before.count('"') % 2 == 0 and before.count("'") % 2 == 0:
                    stripped = before
            lines.append(stripped)
        return '\n'.join(lines)

    normalized = _strip_lua_comments(script_content)

    # 1. 检测危险函数调用
    for pattern, name in _DANGEROUS_PATTERNS:
        if re.search(pattern, normalized, re.IGNORECASE):
            return False, f'脚本包含危险调用: {name}，已被安全策略拦截'

    # 2. 检测 require 调用 — 仅允许白名单模块
    require_pattern = re.compile(
        r'require\s*\(\s*[\'"]([^\'"]+)[\'"]\s*\)|'
        r'require\s+[\'"]([^\'"]+)[\'"]',
        re.IGNORECASE
    )
    for m in require_pattern.finditer(normalized):
        mod_name = m.group(1) or m.group(2)
        if mod_name and mod_name not in _NSE_ALLOWED_MODULES:
            return False, f'脚本引用了非白名单模块: require("{mod_name}")，已被安全策略拦截'

    # 3. 额外检查：禁止通过 local 别名绕过（如 local r = require; r("os")）
    alias_require_pattern = re.compile(
        r'local\s+(\w+)\s*=\s*require\b',
        re.IGNORECASE
    )
    aliases = set()
    for m in alias_require_pattern.finditer(normalized):
        aliases.add(m.group(1))
    if aliases:
        for alias in aliases:
            call_pattern = re.compile(rf'\b{re.escape(alias)}\s*\(\s*[\'"]([^\'"]+)[\'"]\s*\)')
            for m in call_pattern.finditer(normalized):
                mod_name = m.group(1)
                if mod_name not in _NSE_ALLOWED_MODULES:
                    return False, f'脚本通过别名 {alias} 引用了非白名单模块: "{mod_name}"，已被安全策略拦截'

    return True, ''


def _clean_nse_script(content):
    content = re.sub(r'^```(?:lua|nse)?\s*', '', content, flags=re.MULTILINE)
    content = re.sub(r'```\s*$', '', content, flags=re.MULTILINE)
    content = content.strip()
    has_description = 'description' in content
    has_rule = any(rule in content for rule in ['portrule', 'hostrule', 'prerule', 'postrule'])
    if not has_description or not has_rule:
        raise ValueError(f"生成的脚本缺少必需的 NSE 结构: description={'有' if has_description else '无'}, *rule={'有' if has_rule else '无'}")

    # P0 安全加固：静态分析阻断 RCE 攻击向量
    is_safe, reason = _validate_nse_safety(content)
    if not is_safe:
        raise ValueError(f"脚本安全审查未通过: {reason}")

    return content

def _extract_target(requirement_text):
    if not requirement_text:
        return ''
    m = re.search(r'https?://[^\s,;，；\u3001]+', requirement_text)
    return m.group(0) if m else ''

@nmap_bp.route('/generate', methods=['POST'])
@login_required
def generate_nmap_script():
    """AI 生成 Nmap NSE Lua 脚本"""
    try:
        data = request.get_json()
        requirement = data.get('requirement', '')
        script_name = data.get('name', f"nmap_{datetime.now().strftime('%Y%m%d_%H%M%S')}")
        description = data.get('description', '')

        if not requirement:
            return jsonify({'success': False, 'error': '请提供扫描需求描述'}), 400

        os.makedirs(NMAP_SCRIPTS_DIR, exist_ok=True)
        existing = [f for f in os.listdir(NMAP_SCRIPTS_DIR)
                    if f.startswith(script_name) and f.endswith('.nse')]
        if existing:
            return jsonify({
                'success': False,
                'error': '有相同名称脚本存在，请修改脚本名称'
            }), 409

        script_id = str(uuid.uuid4())

        prompt_template_id = data.get('prompt_template_id')
        if prompt_template_id:
            from models import PromptTemplate
            tmpl = PromptTemplate.query.get(int(prompt_template_id))
            if not tmpl or not tmpl.is_active:
                return jsonify({'success': False, 'error': 'Prompt 模板不存在或已禁用'}), 400
            prompt = tmpl.content.replace('{requirement}', requirement)
        else:
            prompt_parts = [
            "请根据以下扫描需求，生成一个完整的 Nmap NSE Lua 脚本。",
            "",
            "## 扫描需求",
            requirement,
            "",
            "## NSE 脚本必须遵循的结构",
            "",
            '### 1. 元数据 (Metadata)',
            '```lua',
            'description = [[',
            '  脚本功能描述（第一行会成为简短摘要）',
            '  详细说明脚本的用途和使用场景',
            ']]',
            'author = "AI Generator"',
            'license = "Same as Nmap"',
            'categories = {"discovery", "safe"}',
            '```',
            "",
            '### 2. 执行规则 (Rule) - 四选一',
            '```lua',
            '-- portrule: 针对每个匹配端口执行（最常用）',
            'portrule = function(host, port)',
            '    return port.number == 80 and port.protocol == "tcp" and port.state == "open"',
            'end',
            '',
            '-- hostrule: 针对每个匹配主机执行',
            'hostrule = function(host)',
            '    return true',
            'end',
            '',
            '-- prerule: 扫描前执行一次',
            'prerule = function()',
            '    return true',
            'end',
            '',
            '-- postrule: 扫描后执行一次',
            'postrule = function()',
            '    return true',
            'end',
            '```',
            "",
            '### 3. 动作函数 (Action)',
            '```lua',
            'action = function(host, port)',
            '    -- 核心逻辑：检测/扫描/收集信息',
            '    return "检测结果: xxx"',
            '    -- 或返回 table 进行格式化输出',
            'end',
            '```',
            "",
            "## NSE 常用库",
            "",
            "| 库名 | 用途 |",
            "|------|------|",
            "| `shortport` | 简化端口规则，如 `shortport.http` |",
            "| `http` | HTTP 请求/响应处理 |",
            "| `https` | HTTPS 请求 |",
            "| `stdnse` | 输出格式化、调试信息 |",
            "| `sslcert` | SSL/TLS 证书信息 |",
            "| `ssh2` | SSH 相关 |",
            "| `smb` | SMB 协议 |",
            "",
            "## 常用 portrule 模式",
            "",
            '```lua',
            '-- 检测 HTTP/HTTPS 服务',
            'portrule = shortport.http',
            '',
            '-- 检测特定端口开放',
            'portrule = function(host, port)',
            '    return port.number == 80 and port.state == "open"',
            'end',
            '',
            '-- 检测特定服务',
            'portrule = function(host, port)',
            '    return port.service == "http" and port.state == "open"',
            'end',
            '',
            '-- 组合条件',
            'portrule = function(host, port)',
            '    return (port.number == 80 or port.number == 443)',
            '        and port.protocol == "tcp"',
            '        and port.state == "open"',
            'end',
            '```',
            "",
            "## 常用 action 模式",
            "",
            '```lua',
            '-- 发送 HTTP 请求',
            'action = function(host, port)',
            '    local http = require "http"',
            '    local response = http.get(host, port, "/")',
            '    if response.status == 200 then',
            '        return "HTTP Server: " .. (response.header["server"] or "unknown")',
            '    end',
            'end',
            '',
            '-- 返回结构化表格（自动格式化）',
            'action = function(host, port)',
            '    return {',
            '        port = port.number,',
            '        service = port.service,',
            '        state = "open"',
            '    }',
            'end',
            '',
            '-- 使用 stdnse 格式化输出',
            'action = function(host, port)',
            '    local stdnse = require "stdnse"',
            '    return stdnse.format_output(true, {',
            '        "检测到服务: " .. port.service,',
            '        "端口: " .. port.number,',
            '        "协议: " .. port.protocol',
            '    })',
            'end',
            '```',
            "",
            "## 完整示例",
            "",
            '```lua',
            'local http = require "http"',
            'local shortport = require "shortport"',
            '',
            'description = [[',
            '  检测 HTTP 服务标题和服务器版本',
            '  对目标主机的 80 端口发送 HTTP 请求，获取 Server 响应头',
            ']]',
            'author = "AI Generator"',
            'license = "Same as Nmap"',
            'categories = {"discovery", "safe"}',
            '',
            'portrule = shortport.http',
            '',
            'action = function(host, port)',
            '    local response = http.get(host, port, "/")',
            '    if response and response.status == 200 then',
            '        local server = response.header["server"] or "unknown"',
            '        return string.format("Server: %s (Status: %d)", server, response.status)',
            '    end',
            '    return nil',
            'end',
            '```',
            "",
            "请直接输出 NSE Lua 脚本内容（不要包含 markdown 代码块标记）：",
        ]

            prompt = "\n".join(prompt_parts)

        openai_service = get_fresh_ai_service()
        start_time = datetime.now()
        script_content = openai_service.generate_text(prompt)
        generation_time = int((datetime.now() - start_time).total_seconds() * 1000)
        try:
            log_entry = AiResponseLog(
                platform='nmap', req_type='generate',
                req_id=script_id, req_prompt=prompt,
                resp_content=script_content.encode('utf-8') if script_content else None,
                model=openai_service.get_config_from_db().get('model', None),
                duration_ms=generation_time,
                script_name=script_name,
                created_by=getattr(g.current_user, 'username', None) if _get_user_id() else None,
                status='success' if script_content and len(script_content) > 20 else 'failed',
                error_message=None if script_content and len(script_content) > 20 else 'AI returned empty or short content'
            )
            db.session.add(log_entry)
            db.session.commit()
        except Exception as log_err:
            db.session.rollback()
            print(f'[WARN] AiResponseLog failed: {log_err}')

        script_content = _clean_nse_script(script_content)

        script_filename = f"{script_name}_{script_id}.nse"
        script_path = os.path.join(NMAP_SCRIPTS_DIR, script_filename)
        with open(script_path, 'w', encoding='utf-8') as f:
            f.write(script_content)
        os.chmod(script_path, 0o644)

        scan_record = NmapScan(
            scan_id=script_id,
            name=script_name,
            description=description,
            target=_extract_target(requirement),
            script_content=script_content,
            script_path=script_path,
            output_format='xml',
            status='generated',
            model_used=openai_service.get_config_from_db().get('model', 'unknown'),
            generation_time=generation_time,
            created_by=_get_user_id()
        )
        db.session.add(scan_record)
        db.session.commit()

        return jsonify({
            'success': True,
            'scan_id': script_id,
            'name': script_name,
            'path': script_path,
            'content': script_content,
            'generation_time': generation_time,
            'created_at': datetime.now().isoformat()
        })

    except ValueError as e:
        return jsonify({'success': False, 'error': str(e)}), 400
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500


@nmap_bp.route('/list', methods=['GET'])
def list_nmap_scripts():
    """获取 Nmap 脚本列表"""
    try:
        keyword = request.args.get('keyword', '').strip()

        records = NmapScan.query.filter(NmapScan.status != 'deleted').order_by(NmapScan.created_at.desc()).all()
        # 查询用户映射
        user_ids = {r.created_by for r in records if r.created_by}
        user_map = {}
        if user_ids:
            for u in User.query.filter(User.id.in_(list(user_ids))).all():
                user_map[u.id] = u.username
        scripts = []
        for r in records:
            if keyword and keyword.lower() not in r.name.lower():
                continue
            scripts.append({
                'scan_id': r.scan_id,
                'name': r.name,
                'description': r.description or '',
                'path': r.script_path,
                'target': r.target,
                'size': len(r.script_content) if r.script_content else 0,
                'modified': r.updated_at.isoformat() if r.updated_at else '',
                'status': r.status,
                'created_at': r.created_at.isoformat() if r.created_at else None,
                'created_by': r.created_by or '-',
                'created_by_name': user_map.get(r.created_by, '-') if r.created_by else '-'
            })

        return jsonify({'success': True, 'scripts': scripts, 'total': len(scripts)})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@nmap_bp.route('/tasks', methods=['GET'])
def list_nmap_tasks():
    """获取 Nmap 执行任务列表（首页 Dashboard 用）"""
    try:
        limit = int(request.args.get('limit', 20))
        records = NmapTask.query.order_by(NmapTask.created_at.desc()).limit(limit).all()
        user_ids = {r.created_by for r in records if r.created_by}
        user_map = {}
        if user_ids:
            for u in User.query.filter(User.id.in_(list(user_ids))).all():
                user_map[u.id] = u.username
        tasks = []
        for r in records:
            tasks.append({
                'task_id': r.task_id,
                'task_name': r.task_name,
                'scan_id': r.scan_id,
                'scan_name': r.scan_name,
                'target': r.target,
                'status': r.status,
                'progress': r.progress if r.progress is not None else 0,
                'message': r.message or '',
                'created_at': r.created_at.isoformat() if r.created_at else None,
                'created_by': r.created_by or '-',
                'created_by_name': user_map.get(r.created_by, '-') if r.created_by else '-'
            })
        return jsonify({'success': True, 'tasks': tasks, 'total': len(tasks)})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@nmap_bp.route('/<scan_id>', methods=['GET'])
def get_nmap_script(scan_id):
    """获取脚本详情（含完整内容）"""
    try:
        record = NmapScan.query.filter_by(scan_id=scan_id).first()
        if not record or record.status == 'deleted':
            return jsonify({'success': False, 'error': '脚本不存在'}), 404
        return jsonify({
            'success': True,
            'scan_id': record.scan_id,
            'name': record.name,
            'content': record.script_content,
            'path': record.script_path,
            'target': record.target,
            'status': record.status,
            'model_used': record.model_used,
            'created_at': record.created_at.isoformat() if record.created_at else None
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@nmap_bp.route('/<scan_id>', methods=['DELETE'])
def delete_nmap_script(scan_id):
    """删除 Nmap 脚本"""
    try:
        record = NmapScan.query.filter_by(scan_id=scan_id).first()
        if not record:
            return jsonify({'success': False, 'error': '脚本不存在'}), 404

        record.status = 'deleted'
        db.session.commit()

        if record.script_path and os.path.exists(record.script_path):
            os.remove(record.script_path)

        return jsonify({'success': True, 'message': '脚本已删除'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500


@nmap_bp.route('/import', methods=['POST'])
@login_required
def import_nmap_script():
    """导入 Nmap 脚本（支持文件上传和文本粘贴）"""
    try:
        content_type = request.content_type or ''

        if 'multipart/form-data' in content_type:
            file = request.files.get('file')
            if not file:
                return jsonify({'success': False, 'error': '未上传文件'}), 400
            content = file.read().decode('utf-8', errors='ignore')
            filename = file.filename
        else:
            data = request.get_json()
            content = data.get('content', '')
            filename = data.get('filename', 'imported')

        if not content:
            return jsonify({'success': False, 'error': '文件内容为空'}), 400

        content = _clean_nse_script(content)

        script_name = os.path.splitext(os.path.basename(filename))[0]
        if not script_name:
            script_name = f"imported_{datetime.now().strftime('%Y%m%d_%H%M%S')}"

        existing = NmapScan.query.filter_by(name=script_name, status='generated').first()
        if existing:
            return jsonify({
                'success': False,
                'error': '有相同名称脚本存在，请修改脚本名称'
            }), 409

        script_id = str(uuid.uuid4())
        script_filename = f"{script_name}_{script_id}.nse"

        os.makedirs(NMAP_SCRIPTS_DIR, exist_ok=True)
        script_path = os.path.join(NMAP_SCRIPTS_DIR, script_filename)
        with open(script_path, 'w', encoding='utf-8') as f:
            f.write(content)

        scan_record = NmapScan(
            scan_id=script_id,
            name=script_name,
            target='',
            script_content=content,
            script_path=script_path,
            output_format='xml',
            status='generated',
            created_by=_get_user_id()
        )
        db.session.add(scan_record)
        db.session.commit()

        return jsonify({
            'success': True,
            'scan_id': script_id,
            'content': content,
            'name': script_name,
            'path': script_path,
            'message': '文件导入成功'
        })

    except ValueError as e:
        return jsonify({'success': False, 'error': str(e)}), 400
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@nmap_bp.route('/execute', methods=['POST'])
@login_required
def execute_nmap_scan():
    """执行 Nmap NSE 脚本扫描"""
    try:
        data = request.get_json()
        scan_id = data.get('scan_id', '')
        target = data.get('target', '')
        scan_name = data.get('name', f"scan_{datetime.now().strftime('%Y%m%d_%H%M%S')}")
        prompt_template_id = data.get('prompt_template_id')

        if not target:
            return jsonify({'success': False, 'error': '请提供扫描目标'}), 400
        if not scan_id:
            return jsonify({'success': False, 'error': '请提供脚本ID'}), 400

        # 重名检查：不允许同名任务
        dup = NmapTask.query.filter_by(task_name=scan_name).first()
        if dup:
            return jsonify({'success': False, 'error': f'同名任务已存在: {scan_name}'}), 409

        target_stripped = target.strip()
        # 支持 URL 格式：提取 hostname
        url_match = re.match(r'^https?://([^:/]+)', target_stripped)
        if url_match:
            target_stripped = url_match.group(1)
        if not re.match(r'^[\w\.\-]+$', target_stripped):
            return jsonify({'success': False, 'error': '扫描目标格式无效，请输入 IP 地址、域名或 URL'}), 400

        record = NmapScan.query.filter_by(scan_id=scan_id).first()
        if not record:
            return jsonify({'success': False, 'error': '脚本不存在或未生成'}), 404

        script_path = record.script_path
        if not script_path or not os.path.exists(script_path):
            return jsonify({'success': False, 'error': '脚本文件不存在'}), 404

        nmap_path = Config.get_nmap_path()
        if sys.platform == 'win32' and not nmap_path.lower().endswith('.exe'):
            exe_path = nmap_path + '.exe'
            if os.path.exists(exe_path):
                nmap_path = exe_path

        os.makedirs(NMAP_RESULTS_DIR, exist_ok=True)
        ts = datetime.now().strftime('%H%M%S%f')
        output_prefix = os.path.join(NMAP_RESULTS_DIR, f"{scan_name}_{scan_id}_{ts}")

        command = [nmap_path, '-Pn', '--script', script_path, target_stripped, '-oA', output_prefix, '-T4']

        execution_id = f"{scan_name}_{scan_id}_{datetime.now().strftime('%H%M%S%f')}"

        # 创建执行任务记录
        try:
            task = NmapTask(
                task_id=execution_id,
                task_name=scan_name,
                scan_id=scan_id,
                scan_name=record.name,
                target=target_stripped,
                status='pending',
                progress=0,
                message='准备执行...',
                nmap_args=' '.join(command),
                created_by=_get_user_id()
            )
            db.session.add(task)
            db.session.commit()
        except Exception as e:
            db.session.rollback()
            print(f'[WARN] NmapTask create failed: {e}')

        _cleanup_old_results()
        with _scan_store_lock:
            _scan_results_store[execution_id] = {'status': 'running', 'target': target_stripped, 'prompt_template_id': prompt_template_id, 'created_by': _get_user_id()}
        
        # 用于停止扫描的控制变量
        stop_event = threading.Event()
        flask_app = current_app._get_current_object()

        def run_scan():
            start_time = time.time()
            _created_by = _scan_results_store.get(execution_id, {}).get('created_by')

            # 验证阶段
            with flask_app.app_context():
                task = NmapTask.query.filter_by(task_id=execution_id).first()
                if task:
                    task.status = 'validating'
                    task.progress = 10
                    task.message = '验证脚本参数...'
                    db.session.commit()

            _exec_log = None
            try:
                with flask_app.app_context():
                    _exec_log = AiResponseLog(
                        platform='nmap', req_type='execute', req_id=execution_id,
                        req_prompt=f'Nmap scan: {target_stripped}',
                        model=None, duration_ms=None,
                        created_by=_created_by,
                        script_name=scan_name, status='running'
                    )
                    db.session.add(_exec_log)
                    db.session.commit()
            except Exception:
                pass
            heartbeat_stop = threading.Event()
            def heartbeat_worker():
                while not heartbeat_stop.is_set() and not stop_event.is_set():
                    try:
                        with flask_app.app_context():
                            task = NmapTask.query.filter_by(task_id=execution_id).first()
                            if task and task.status in ('running', 'pending'):
                                task.last_heartbeat = datetime.now()
                                db.session.commit()
                    except Exception:
                        pass
                    heartbeat_stop.wait(30)
            hb_thread = threading.Thread(target=heartbeat_worker, daemon=True)
            hb_thread.start()

            try:
                process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
                with _scan_store_lock:
                    if execution_id in _scan_results_store:
                        _scan_results_store[execution_id]['_process'] = process
                        _scan_results_store[execution_id]['_stop_event'] = stop_event

                # 开始执行
                with flask_app.app_context():
                    task = NmapTask.query.filter_by(task_id=execution_id).first()
                    if task:
                        task.status = 'running'
                        task.progress = 30
                        task.message = '扫描执行中...'
                        db.session.commit()

                try:
                    stdout, stderr = process.communicate(timeout=600)
                    return_code = process.returncode
                except subprocess.TimeoutExpired:
                    process.kill()
                    stdout, stderr = process.communicate()
                    return_code = -1
                    heartbeat_stop.set()
                    _cleanup_output_files(output_prefix)
                    with flask_app.app_context():
                        task = NmapTask.query.filter_by(task_id=execution_id).first()
                        if task:
                            task.status = 'timeout'
                            task.progress = 100
                            task.message = '扫描超时（10分钟限制）'
                            task.execution_time = int(time.time() - start_time)
                            db.session.commit()
                        if _exec_log:
                            _exec_log.status = 'failed'
                            _exec_log.error_message = '扫描超时（10分钟限制）'
                            _exec_log.duration_ms = int(time.time() - start_time) * 1000
                            db.session.commit()
                    with _scan_store_lock:
                        _scan_results_store[execution_id] = {
                            'status': 'timeout', 'error': '扫描超时（10分钟限制）', 'created_by': _created_by
                        }
                    return

                if stop_event.is_set():
                    heartbeat_stop.set()
                    _cleanup_output_files(output_prefix)
                    with flask_app.app_context():
                        task = NmapTask.query.filter_by(task_id=execution_id).first()
                        if task:
                            task.status = 'stopped'
                            task.progress = 100
                            task.message = '用户手动停止'
                            task.execution_time = int(time.time() - start_time)
                            db.session.commit()
                        if _exec_log:
                            _exec_log.status = 'failed'
                            _exec_log.error_message = '用户手动停止'
                            _exec_log.duration_ms = int(time.time() - start_time) * 1000
                            db.session.commit()
                    with _scan_store_lock:
                        _scan_results_store[execution_id] = {
                            'status': 'stopped', 'stdout': stdout[:50000], 'stderr': stderr[:50000],
                            'target': target, 'message': '扫描已被用户手动停止', 'created_by': _created_by
                        }
                    return

                heartbeat_stop.set()
                elapsed = int(time.time() - start_time)
                xml_path = f"{output_prefix}.xml"
                xml_content = ''
                if os.path.exists(xml_path):
                    with open(xml_path, 'r', encoding='utf-8') as f:
                        xml_content = f.read()

                for ext in ('.nmap', '.gnmap'):
                    orphan = f"{output_prefix}{ext}"
                    if os.path.exists(orphan): os.remove(orphan)

                with flask_app.app_context():
                    task = NmapTask.query.filter_by(task_id=execution_id).first()
                    if task:
                        task.target = target
                        task.nmap_args = ' '.join(command)
                        task.result_path = xml_path
                        task.result_content = xml_content[:100000]
                        task.status = 'completed' if return_code == 0 else 'failed'
                        task.progress = 100
                        task.message = '扫描完成' if return_code == 0 else f'扫描失败 (exit {return_code})'
                        task.execution_time = elapsed
                        db.session.commit()
                    if _exec_log:
                        try:
                            _exec_log.status = 'success' if return_code == 0 else 'failed'
                            _exec_log.duration_ms = elapsed * 1000
                            if return_code != 0:
                                _exec_log.error_message = stderr[:500]
                            db.session.commit()
                        except Exception:
                            pass
                    # NmapScanReport
                    try:
                        report_id = str(uuid.uuid4())
                        report_created_by = _created_by or (task.created_by if task else None)
                        scan_report = NmapScanReport(
                            report_id=report_id, scan_id=scan_id, scan_name=scan_name, target=target,
                            report_type='nmap_scan', file_name=os.path.basename(xml_path) if os.path.exists(xml_path) else '',
                            file_path=xml_path if os.path.exists(xml_path) else '',
                            file_size=os.path.getsize(xml_path) if os.path.exists(xml_path) else 0,
                            status='completed' if return_code == 0 else 'failed', created_by=report_created_by
                        )
                        db.session.add(scan_report)
                        db.session.commit()
                    except Exception:
                        db.session.rollback()

                with _scan_store_lock:
                    _scan_results_store[execution_id] = {
                        'status': 'completed' if return_code == 0 else 'failed',
                        'stdout': stdout[:50000], 'stderr': stderr[:50000],
                        'xml_result': xml_content, 'return_code': return_code,
                        'target': target, 'created_by': _created_by
                    }
            except subprocess.TimeoutExpired:
                heartbeat_stop.set()
                _cleanup_output_files(output_prefix)
                with flask_app.app_context():
                    task = NmapTask.query.filter_by(task_id=execution_id).first()
                    if task:
                        task.status = 'timeout'
                        task.execution_time = int(time.time() - start_time)
                        db.session.commit()
                with _scan_store_lock:
                    _scan_results_store[execution_id] = {
                        'status': 'timeout', 'error': '扫描超时（10分钟限制）', 'created_by': _created_by
                    }
            except Exception as e:
                heartbeat_stop.set()
                _cleanup_output_files(output_prefix)
                with flask_app.app_context():
                    task = NmapTask.query.filter_by(task_id=execution_id).first()
                    if task:
                        task.status = 'failed'
                        task.execution_time = int(time.time() - start_time)
                        db.session.commit()
                    if _exec_log:
                        _exec_log.status = 'failed'
                        _exec_log.error_message = str(e)[:500]
                        _exec_log.duration_ms = int(time.time() - start_time) * 1000
                        db.session.commit()
                with _scan_store_lock:
                    _scan_results_store[execution_id] = {
                        'status': 'failed', 'error': str(e)[:500], 'created_by': _created_by
                    }

        thread = threading.Thread(target=run_scan, daemon=True)
        thread.start()

        return jsonify({
            'success': True,
            'scan_id': scan_id,
            'scan_name': scan_name,
            'execution_id': execution_id,
            'status': 'running',
            'message': '扫描已启动'
        })

    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@nmap_bp.route('/stop/<execution_id>', methods=['POST'])
def stop_nmap_scan(execution_id):
    """停止扫描任务"""
    try:
        with _scan_store_lock:
            result = _scan_results_store.get(execution_id, {})

        if not result:
            return jsonify({'success': False, 'error': '扫描任务不存在'}), 404

        # 标记取消 AI 分析
        with _scan_store_lock:
            if execution_id in _scan_results_store:
                _scan_results_store[execution_id]['_ai_cancelled'] = True
                _scan_results_store[execution_id]['ai_status'] = 'cancelled'

        if result.get('status') != 'running':
            return jsonify({'success': True, 'message': '扫描已停止'})

        # 停止扫描子进程
        stop_event = result.get('_stop_event')
        if stop_event:
            stop_event.set()

        process = result.get('_process')
        if process and process.poll() is None:
            process.kill()
            try:
                process.wait(timeout=5)
            except:
                pass

        with _scan_store_lock:
            existing = _scan_results_store.get(execution_id, {})
            _scan_results_store[execution_id] = {
                'status': 'stopped',
                'target': result.get('target', ''),
                'message': '扫描已被用户手动停止',
                'created_by': existing.get('created_by')
            }

        return jsonify({'success': True, 'message': '扫描已停止'})

    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@nmap_bp.route('/result/<execution_id>', methods=['GET'])
def get_nmap_result(execution_id):
    """获取扫描结果（AI 安全分析在后台异步执行，不阻塞本接口）"""
    try:
        with _scan_store_lock:
            result = _scan_results_store.get(execution_id, {})
            result = result.copy() if result else {}

        if not result:
            return jsonify({'success': False, 'error': '扫描结果不存在'}), 404

        status = result.get('status')
        if status == 'running':
            return jsonify({'success': True, 'execution_id': execution_id, 'status': 'running', 'message': '扫描进行中'})

        response = {
            'success': True,
            'execution_id': execution_id,
            'status': result.get('status'),
            'stdout': result.get('stdout', ''),
            'stderr': result.get('stderr', ''),
            'xml_result': result.get('xml_result', ''),
            'target': result.get('target', ''),
            'ai_status': result.get('ai_status', ''),
            'error': result.get('error', '')
        }

        if result.get('status') == 'completed':
            ai_analysis = result.get('ai_analysis')
            if ai_analysis is not None:
                # AI 分析已完成，直接返回
                response['ai_analysis'] = ai_analysis
            elif result.get('ai_status') == 'analyzing':
                # AI 分析进行中
                response['ai_status'] = 'analyzing'
            elif result.get('stdout') and not result.get('_ai_cancelled'):
                # 首次触发 AI 分析：后台线程执行，不阻塞接口
                with _scan_store_lock:
                    _scan_results_store[execution_id]['ai_status'] = 'analyzing'
                response['ai_status'] = 'analyzing'
                # 后台线程跑 AI，可被 stop 取消
                _start_ai_analysis_async(execution_id, result['stdout'], result.get('target', ''), result.get('prompt_template_id'))

            if result.get('xml_result'):
                suggestions = _generate_jmeter_suggestions(result['xml_result'])
                response['jmeter_suggestions'] = suggestions

        return jsonify(response)

    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


def _start_ai_analysis_async(execution_id, stdout, target, prompt_template_id=None):
    """后台线程执行 AI 分析"""
    flask_app = current_app._get_current_object()

    def _run_ai():
        with flask_app.app_context():
            try:
                short_output = stdout[:8000] if len(stdout) > 8000 else stdout

                if prompt_template_id:
                    from models import PromptTemplate
                    tmpl = PromptTemplate.query.get(int(prompt_template_id))
                    if tmpl and tmpl.is_active and tmpl.content:
                        prompt = tmpl.content.replace('{requirement}', f"扫描目标: {target}\n\n扫描结果:\n{short_output}")
                    else:
                        prompt = None
                else:
                    prompt = None

                if not prompt:
                    prompt = f"""请作为网络安全专家，基于以下 Nmap 扫描结果生成专业的安全分析报告。

    扫描目标: {target}

    Nmap 扫描输出:
    ```
    {short_output}
    ```

    请用中文输出，报告要求：
    1. 扫描概要（发现的主机、端口、服务）
    2. 开放端口与服务风险评估
    3. 潜在安全漏洞分析
    4. 安全加固建议（按优先级排序）
    5. 结论与后续建议

    格式清晰专业，必要时使用编号列表。"""

                openai_service = AIService.create()
                ai_analysis = openai_service.generate_text(prompt)
                with _scan_store_lock:
                    entry = _scan_results_store.get(execution_id, {})
                    if entry and not entry.get('_ai_cancelled'):
                        entry['ai_analysis'] = ai_analysis
                        entry['ai_status'] = 'done'
                try:
                    ai_log = AiResponseLog(
                        platform='nmap', req_type='analyze',
                        req_id=execution_id, req_prompt=prompt,
                        resp_content=ai_analysis.encode('utf-8') if ai_analysis else None,
                        model=openai_service.get_config_from_db().get('model', None),
                        script_name=execution_id.split('_')[0] if '_' in execution_id else execution_id,
                        created_by=entry.get('created_by'),
                        status='success' if ai_analysis and len(ai_analysis) > 20 else 'failed',
                        error_message=None if ai_analysis and len(ai_analysis) > 20 else 'AI returned empty analysis'
                    )
                    db.session.add(ai_log)
                    db.session.commit()
                except Exception as log_err:
                    db.session.rollback()
                    print(f'[WARN] AiResponseLog failed: {log_err}')

                # 保存报告到 DB 和文件
                if entry and not entry.get('_ai_cancelled') and ai_analysis:
                    try:
                            created_by = entry.get('created_by')
                            if not created_by:
                                t = NmapTask.query.filter_by(task_id=execution_id).first()
                                if t and t.created_by:
                                    created_by = t.created_by
                            with flask_app.app_context():
                                from config import Config
                                report_id = str(uuid.uuid4())
                                file_name = f"nmap_scan_{report_id[:8]}.md"
                                file_path = os.path.join(Config.NMAP_REPORT_DIR, file_name)
                                os.makedirs(Config.NMAP_REPORT_DIR, exist_ok=True)
                                with open(file_path, 'w', encoding='utf-8') as f:
                                    f.write(ai_analysis)
                                file_size = os.path.getsize(file_path)

                                report = NmapScanReport(
                                    report_id=report_id,
                                    scan_id=execution_id.split('_')[2] if len(execution_id.split('_')) > 2 else None,
                                    scan_name=execution_id.split('_')[0] if '_' in execution_id else execution_id,
                                    target=target,
                                    report_type='nmap_scan',
                                    file_name=file_name,
                                    file_path=file_path,
                                    file_size=file_size,
                                    ai_analysis=ai_analysis,
                                    created_by=created_by,
                                )
                                db.session.add(report)
                                db.session.commit()
                    except Exception as save_err:
                        print(f"[NMAP] 保存扫描报告失败: {save_err}")

            except Exception as e:
                with _scan_store_lock:
                    if execution_id in _scan_results_store:
                        entry = _scan_results_store[execution_id]
                        if not entry.get('_ai_cancelled'):
                            entry['ai_analysis'] = f"AI 分析生成失败: {str(e)}"
                            entry['ai_status'] = 'done'

    thread = threading.Thread(target=_run_ai, daemon=True)
    thread.start()




@nmap_bp.route('/status/<execution_id>', methods=['GET'])
def get_scan_status(execution_id):
    """获取扫描执行状态"""
    try:
        with _scan_store_lock:
            result = _scan_results_store.get(execution_id, {})
            result = result.copy() if result else {}
        if not result:
            return jsonify({'success': False, 'error': '扫描任务不存在'}), 404
        return jsonify({
            'success': True,
            'execution_id': execution_id,
            'status': result.get('status', 'unknown')
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


def _generate_jmeter_suggestions(xml_result):
    """解析 Nmap XML 结果，生成 JMeter 可识别的接口测试建议"""
    import xml.etree.ElementTree as ET

    suggestions = []

    try:
        root = ET.fromstring(xml_result)
        for host in root.findall('.//host'):
            host_info = {}
            address = host.find('address[@addrtype="ipv4"]')
            if address is not None:
                host_info['ip'] = address.get('addr')

            hostnames = host.find('hostnames')
            if hostnames is not None:
                hostname = hostnames.find('hostname')
                if hostname is not None:
                    host_info['hostname'] = hostname.get('name')

            for port in host.findall('.//port[state="open"]'):
                port_id = port.get('portid')
                protocol = port.get('protocol', 'tcp')
                service = port.find('service')
                service_name = service.get('name', 'unknown') if service is not None else 'unknown'
                service_product = service.get('product', '') if service is not None else ''

                suggestion = {
                    'host': host_info.get('ip', ''),
                    'hostname': host_info.get('hostname', ''),
                    'port': port_id,
                    'protocol': protocol,
                    'service': service_name,
                    'product': service_product,
                }

                if service_name in ('http', 'https', 'ssl', 'http-proxy', 'http-alt', 'https-alt'):
                    scheme = 'https' if service_name in ('https', 'ssl', 'https-alt') else 'http'
                    suggestion['jmeter_test'] = {
                        'type': 'HTTP',
                        'url': f"{scheme}://{host_info.get('hostname', host_info.get('ip', ''))}:{port_id}",
                        'method': 'GET',
                        'description': f"{service_product} - {service_name} 服务"
                    }
                elif service_name == 'ssh':
                    suggestion['jmeter_test'] = {
                        'type': 'TCP',
                        'host': host_info.get('ip', ''),
                        'port': port_id,
                        'description': f"SSH 服务 ({service_product})"
                    }
                elif service_name in ('mysql', 'postgresql', 'mssql', 'oracle', 'mongodb'):
                    suggestion['jmeter_test'] = {
                        'type': 'JDBC',
                        'host': host_info.get('ip', ''),
                        'port': port_id,
                        'database_type': service_name,
                        'description': f"{service_name} 数据库 ({service_product})"
                    }

                if suggestion.get('jmeter_test'):
                    suggestions.append(suggestion)

    except ET.ParseError:
        suggestions.append({
            'error': 'XML 解析失败',
            'raw_output': xml_result[:500]
        })

    return suggestions


@nmap_bp.route('/generate-api-test', methods=['POST'])
@login_required
def generate_api_test():
    """Nmap 扫描目标 + AI 生成 API 测试建议"""
    try:
        data = request.get_json()
        target = data.get('target', '').strip()
        requirement = data.get('requirement', '')
        prompt_template_id = data.get('prompt_template_id')

        if not target:
            return jsonify({'success': False, 'error': '请输入目标 URL'}), 400

        url_match = re.match(r'^https?://([^:/]+)', target)
        host = url_match.group(1) if url_match else target.split('/')[0]

        import subprocess
        nmap_cmd = ['nmap', '-Pn', '-sV', '--top-ports', '100', '-T4', host]
        try:
            result = subprocess.run(nmap_cmd, capture_output=True, text=True, timeout=120)
            scan_output = result.stdout
            if result.returncode != 0:
                scan_output = scan_output or result.stderr
        except subprocess.TimeoutExpired:
            return jsonify({'success': False, 'error': '扫描超时'}), 500
        except FileNotFoundError:
            return jsonify({'success': False, 'error': 'Nmap 未安装'}), 500

        short_output = scan_output[:6000] if len(scan_output) > 6000 else scan_output

        if prompt_template_id:
            from models import PromptTemplate
            tmpl = PromptTemplate.query.get(int(prompt_template_id))
            if tmpl and tmpl.is_active and tmpl.content:
                ai_prompt = tmpl.content.replace('{requirement}', f"目标: {target}\n\n扫描结果:\n{short_output}")
            else:
                ai_prompt = None
        else:
            ai_prompt = None

        if not ai_prompt:
            ai_prompt = f"""请基于以下 Nmap 扫描结果，为目标 {target} 推荐可能存在的 API 端点及测试建议。

扫描结果:
```
{short_output}
```

输出格式（每条一行）：
建议接口URL: 请求方法: 请求体示例(JSON): 说明
如果扫描结果中包含 HTTP/HTTPS 服务，请根据常见 Web API 模式推荐端点。
如果没有明显 Web 服务，则根据开放端口推荐对应协议的测试方式。"""

        from services.ai_service import AIService
        ai_service = AIService.create()
        ai_result = ai_service.generate_text(ai_prompt)

        # AiResponseLog
        try:
            ai_log = AiResponseLog(
                platform='nmap', req_type='generate_api_test',
                req_id=report_id or '', req_prompt=ai_prompt,
                resp_content=ai_result.encode('utf-8') if ai_result else None,
                model=ai_service.get_config_from_db().get('model', None),
                status='success' if ai_result and len(ai_result) > 20 else 'failed'
            )
            db.session.add(ai_log)
            db.session.commit()
        except Exception:
            db.session.rollback()

        # 保存报告
        from config import Config
        report_id = str(uuid.uuid4())
        file_name = f"api_suggest_{report_id[:8]}.md"
        file_path = os.path.join(Config.NMAP_API_DIR, file_name)
        os.makedirs(Config.NMAP_API_DIR, exist_ok=True)
        with open(file_path, 'w', encoding='utf-8') as f:
            f.write(ai_result)
        file_size = os.path.getsize(file_path)

        report = NmapApiReport(
            report_id=report_id,
            target=target,
            requirement=requirement,
            file_name=file_name,
            file_path=file_path,
            file_size=file_size,
            content=ai_result,
            model_used=ai_service.get_config_from_db().get('model', 'unknown'),
            created_by=_get_user_id()
        )
        db.session.add(report)
        db.session.commit()

        return jsonify({
            'success': True,
            'content': ai_result,
            'target': target,
            'report_id': report_id
        })

    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


# ============================================================
# 报告管理
# ============================================================

@nmap_bp.route('/reports/list', methods=['GET'])
@login_required
def list_reports():
    report_type = request.args.get('type', '')
    page = int(request.args.get('page', 1))
    page_size = int(request.args.get('page_size', 20))

    try:
        from models import User
        user_map = {}
        for u in User.query.all():
            user_map[u.id] = u.username

        if report_type == 'nmap_api':
            q = NmapApiReport.query
        else:
            q = NmapScanReport.query
        total = q.count()
        reports = q.order_by(db.desc('created_at')).offset((page - 1) * page_size).limit(page_size).all()
        result = []
        for r in reports:
            d = r.to_dict()
            d['created_by_name'] = user_map.get(r.created_by, '-')
            result.append(d)
        return jsonify({'success': True, 'reports': result, 'total': total})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@nmap_bp.route('/reports/<report_id>', methods=['GET'])
@login_required
def get_report(report_id):
    try:
        r = NmapScanReport.query.filter_by(report_id=report_id).first()
        if not r:
            r = NmapApiReport.query.filter_by(report_id=report_id).first()
        if not r:
            return jsonify({'success': False, 'error': '报告不存在'}), 404
        d = r.to_dict()
        if isinstance(r, NmapScanReport):
            d['ai_analysis'] = r.ai_analysis
        else:
            d['content'] = r.content
        return jsonify({'success': True, 'report': d})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@nmap_bp.route('/reports/<report_id>/download', methods=['GET'])
@login_required
def download_report(report_id):
    from flask import send_file
    try:
        r = NmapScanReport.query.filter_by(report_id=report_id).first()
        if not r:
            r = NmapApiReport.query.filter_by(report_id=report_id).first()
        if not r or not r.file_path or not os.path.exists(r.file_path):
            return jsonify({'success': False, 'error': '文件不存在'}), 404
        r.download_count = (r.download_count or 0) + 1
        db.session.commit()
        return send_file(r.file_path, as_attachment=True, download_name=r.file_name)
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


# ============================================================
# 批量串行执行（MeterSphere 队列模式）
# ============================================================
_nmap_batch_store = {}
_nmap_batch_lock = threading.Lock()

@nmap_bp.route('/batch-execute', methods=['POST'])
@login_required
def batch_execute_nmap():
    """批量串行执行 Nmap 扫描"""
    data = request.get_json() or {}
    script_ids = data.get('script_ids', [])
    if not script_ids or not isinstance(script_ids, list):
        return jsonify({'success': False, 'error': '请提供要执行的脚本ID列表'}), 400

    batch_id = f"nmap_batch_{datetime.now().strftime('%H%M%S%f')}"
    flask_app = current_app._get_current_object()
    from flask import g
    user_id = _get_user_id()

    with _nmap_batch_lock:
        _nmap_batch_store[batch_id] = {
            'status': 'running', 'total': len(script_ids), 'current': 0,
            'results': [], 'queue': list(script_ids), 'scripts': list(script_ids),
            'flask_app': flask_app, 'user_id': user_id
        }

    _nmap_dequeue_and_run(batch_id)
    return jsonify({'success': True, 'batch_id': batch_id, 'total': len(script_ids)})

def _run_nmap_single(script_id, flask_app, user_id=None):
    """执行单个 Nmap 扫描"""
    report_id = None  # 显式初始化，避免 dir() 反模式
    with flask_app.app_context():
        from models import NmapScan, NmapScanReport
        from config import Config
        import uuid as uuid_mod
        record = NmapScan.query.filter_by(scan_id=script_id).first()
        if not record or not record.script_path or not os.path.exists(record.script_path):
            return {'status': 'error', 'script_id': script_id, 'error': '脚本不存在'}

        target = record.target
        # 支持 URL 格式：提取 hostname
        url_match = re.match(r'^https?://([^:/]+)', target)
        if url_match:
            target = url_match.group(1)
        script_path = record.script_path
        name = record.name
        nmap_path = Config.get_nmap_path()
        os.makedirs(NMAP_RESULTS_DIR, exist_ok=True)
        ts = datetime.now().strftime('%H%M%S%f')
        output_prefix = os.path.join(NMAP_RESULTS_DIR, f"{name}_{script_id}_{ts}")

        command = [nmap_path, '--script', script_path, target, '-oA', output_prefix, '-T4']

        # 创建 NmapTask 记录
        exec_id = f"{name}_{script_id}_{ts}"
        try:
            task = NmapTask(
                task_id=exec_id, task_name=name, scan_id=script_id,
                scan_name=name, target=target, status='running',
                created_by=user_id
            )
            db.session.add(task)
            db.session.commit()
        except Exception:
            db.session.rollback()

        start = time.time()
        try:
            result = subprocess.run(command, capture_output=True, text=True, timeout=600)
            elapsed = int(time.time() - start)
            status = 'completed' if result.returncode == 0 else 'failed'
            record.status = status
            try:
                t = NmapTask.query.filter_by(task_id=exec_id).first()
                if t:
                    t.status = status
                    t.execution_time = elapsed
            except Exception:
                pass
            db.session.commit()

            # 创建 NmapScanReport 记录
            try:
                report_id = str(uuid_mod.uuid4())
                stdout_txt = result.stdout or ''
                # AI 分析
                ai_analysis = stdout_txt[:50000]
                ai = AIService.create()
                ai_prompt = f"请根据以下 Nmap 扫描结果进行安全分析。扫描目标: {target}\n扫描结果:\n{stdout_txt[:6000]}"
                ai_result = ai.generate_text(ai_prompt)
                if ai_result:
                    ai_analysis = ai_result
                # AiResponseLog
                try:
                    ai_log = AiResponseLog(
                        platform='nmap', req_type='batch_execute',
                        req_id=script_id, req_prompt=ai_prompt,
                        resp_content=ai_analysis.encode('utf-8') if ai_analysis else None,
                        model=ai.get_config_from_db().get('model', None) if hasattr(ai, 'get_config_from_db') else None,
                        script_name=name, created_by=user_id,
                        status='success' if ai_analysis and len(ai_analysis) > 20 else 'failed'
                    )
                    db.session.add(ai_log)
                    db.session.commit()
                except Exception as e:
                    print(f"[NMAP batch] AI analysis failed for {name}: {e}")
                report_file = os.path.join(Config.NMAP_REPORT_DIR, f"nmap_batch_{report_id[:8]}.md") if hasattr(Config, 'NMAP_REPORT_DIR') else None
                if report_file:
                    os.makedirs(os.path.dirname(report_file), exist_ok=True)
                    with open(report_file, 'w', encoding='utf-8') as f:
                        f.write(ai_analysis)
                    report = NmapScanReport(
                        report_id=report_id, scan_id=script_id, scan_name=name, target=target,
                        report_type='nmap_scan', file_name=os.path.basename(report_file),
                        file_path=report_file, file_size=min(len(ai_analysis), 50000),
                        ai_analysis=ai_analysis, created_by=user_id)
                    db.session.add(report)
                    db.session.commit()
            except Exception as e:
                print(f"[NMAP batch] Report save failed for {name}: {e}")

            return {'status': status, 'script_id': script_id, 'name': name,
                    'elapsed': elapsed, 'error': None, 'report_id': report_id}
        except subprocess.TimeoutExpired:
            record.status = 'timeout'
            try:
                t = NmapTask.query.filter_by(task_id=exec_id).first()
                if t: t.status = 'timeout'
            except Exception: pass
            db.session.commit()
            return {'status': 'timeout', 'script_id': script_id, 'name': name, 'error': '执行超时'}
        except Exception as ex:
            record.status = 'error'
            try:
                t = NmapTask.query.filter_by(task_id=exec_id).first()
                if t: t.status = 'error'
            except Exception: pass
            db.session.commit()
            return {'status': 'error', 'script_id': script_id, 'name': name, 'error': str(ex)}

def _nmap_dequeue_and_run(batch_id):
    with _nmap_batch_lock:
        batch = _nmap_batch_store.get(batch_id)
        if not batch or not batch.get('queue'):
            if batch:
                batch['status'] = 'completed'
            return
        sid = batch['queue'].pop(0)
        batch['current'] = batch['total'] - len(batch['queue'])
        batch['status'] = 'running'

    def run_one():
        flask_app = batch.get('flask_app') or current_app._get_current_object()
        try:
            result = _run_nmap_single(sid, flask_app, batch.get('user_id'))
        except Exception as ex:
            result = {'status': 'error', 'script_id': sid, 'error': str(ex)}
        with _nmap_batch_lock:
            b = _nmap_batch_store.get(batch_id)
            if b:
                b['results'].append(result)
        _nmap_dequeue_and_run(batch_id)

    threading.Thread(target=run_one, daemon=True).start()

@nmap_bp.route('/batch-result/<batch_id>', methods=['GET'])
def batch_result_nmap(batch_id):
    with _nmap_batch_lock:
        batch = _nmap_batch_store.get(batch_id)
    if not batch:
        return jsonify({'success': False, 'error': '批量任务不存在'}), 404
    return jsonify({
        'success': True, 'status': batch['status'], 'total': batch['total'],
        'current': batch['current'], 'results': batch['results'],
        'scripts': batch.get('scripts', [])
    })

@nmap_bp.route('/batch-generate', methods=['POST'])
@login_required
def batch_generate_nmap():
    """批量生成 Nmap 脚本（DB 持久化）"""
    data = request.get_json() or {}
    requirements = data.get('requirements', [])
    name = data.get('name', f"Nmap批量生成_{datetime.now().strftime('%m%d %H:%M')}")
    if not requirements or not isinstance(requirements, list):
        return jsonify({'success': False, 'error': '请提供需求列表（1~50条）'}), 400
    if len(requirements) > 50:
        return jsonify({'success': False, 'error': '最多支持50条'}), 400

    batch_id = f"nmap_gen_{datetime.now().strftime('%H%M%S%f')}"
    flask_app = current_app._get_current_object()
    import json as _json
    job = BatchJob(
        id=batch_id, name=name, status='running', total=len(requirements), current=0,
        scripts_json=_json.dumps(requirements), results_json=_json.dumps([]),
        created_by=_get_user_id())
    db.session.add(job)
    db.session.commit()

    threading.Thread(target=_nmap_gen_job, args=(batch_id, flask_app), daemon=True).start()
    return jsonify({'success': True, 'batch_id': batch_id, 'total': len(requirements), 'name': name})


def _nmap_gen_job(batch_id, flask_app):
    """后台线程：逐个生成 Nmap 脚本"""
    import json as _json
    results = []
    with flask_app.app_context():
        while True:
            job = db.session.get(BatchJob, batch_id)
            if not job or job.status == 'stopped':
                break
            reqs = _json.loads(job.scripts_json or '[]')
            if job.current >= len(reqs):
                job.status = 'completed'
                db.session.commit()
                break

            req = reqs[job.current]
            try:
                result = _gen_single_nmap(req, flask_app)
            except Exception as e:
                result = {'name': req.get('name', ''), 'status': 'failed', 'error': str(e)}
            results.append(result)

            job.current += 1
            job.results_json = _json.dumps(results)
            job.last_heartbeat = datetime.now()
            db.session.commit()


def _gen_single_nmap(req, flask_app):
    """生成单个 Nmap 脚本，返回 dict"""
    req_name = req.get('name', f"nmap_{datetime.now().strftime('%Y%m%d_%H%M%S')}")
    requirement = req.get('requirement', '')

    if not requirement:
        return {'name': req_name, 'status': 'failed', 'error': '需求为空'}

    with flask_app.app_context():
        try:
            from config import Config
            ai_service = AIService.create()
            script_id = str(uuid.uuid4())
            script_path = os.path.join(Config.NMAP_SCRIPT_DIR, f"{req_name}.nse")

            if os.path.exists(script_path):
                return {'name': req_name, 'status': 'failed', 'error': '同名脚本已存在'}

            prompt = (
                "你是一位 Nmap NSE 脚本编写专家，请根据以下需求，生成一个完整的 NSE Lua 脚本。\n\n"
                "## 测试需求\n" + requirement + "\n\n"
                "## 格式要求\n"
                "1. 使用 NSE（Nmap Scripting Engine）Lua 格式\n"
                "2. 包含标准的 head() 和 action() 函数\n"
                "3. 使用 nmap.registry 注册脚本信息\n"
                "4. categories 设置为 {\"discovery\", \"safe\"}\n"
                "5. 只输出 Lua 代码，不要 markdown 包裹\n"
            )

            raw = ai_service.generate_text(prompt)
            if isinstance(raw, dict):
                code = raw.get('content', '') or raw.get('text', '')
            elif isinstance(raw, str):
                code = raw
            else:
                code = ''
            code = re.sub(r'^```(?:lua|nse)?\s*', '', code, flags=re.MULTILINE).strip()
            code = re.sub(r'```\s*$', '', code, flags=re.MULTILINE).strip()

            if not code or len(code) < 20:
                return {'name': req_name, 'status': 'failed', 'error': 'AI 未返回有效代码'}

            # AiResponseLog
            try:
                ai_log = AiResponseLog(
                    platform='nmap', req_type='batch_generate',
                    req_id=script_id, req_prompt=prompt,
                    resp_content=code.encode('utf-8') if code else None,
                    model=ai_service.get_config_from_db().get('model', None),
                    script_name=req_name,
                    status='success'
                )
                db.session.add(ai_log)
                db.session.commit()
            except Exception:
                db.session.rollback()

            os.makedirs(os.path.dirname(script_path), exist_ok=True)
            with open(script_path, 'w', encoding='utf-8') as f:
                f.write(code)

            from flask import g
            from models import NmapScan
            record = NmapScan(
                scan_id=script_id,
                name=req_name,
                script_path=script_path,
                script_content=code,
                target=_extract_target(requirement),
                created_by=_get_user_id(),
                status='generated'
            )
            db.session.add(record)
            db.session.commit()

            model_used = ai_service.get_config_from_db().get('model', 'unknown')
            return {'script_id': script_id, 'name': req_name, 'status': 'completed',
                    'path': script_path, 'model_used': model_used}
        except Exception as e:
            return {'name': req_name, 'status': 'failed', 'error': str(e)}


@nmap_bp.route('/batch-stop/<batch_id>', methods=['POST'])
@login_required
def batch_stop_nmap_gen(batch_id):
    """停止 NMAP 批量生成任务"""
    job = db.session.get(BatchJob, batch_id)
    if not job:
        return jsonify({'success': False, 'error': '不存在'}), 404
    if job.status != 'running':
        return jsonify({'success': False, 'error': f'状态是{job.status}'}), 400
    job.status = 'stopped'
    db.session.commit()
    return jsonify({'success': True, 'message': '已停止'})

@nmap_bp.route('/batch-list', methods=['GET'])
@login_required
def batch_list_nmap():
    """列出所有 Nmap 批量生成任务（最近 50 条）"""
    import json as _json
    jobs = BatchJob.query.filter(
        BatchJob.id.like('nmap_gen_%'),
        BatchJob.created_by == g.current_user.id
    ).order_by(BatchJob.created_at.desc()).limit(50).all()
    return jsonify({
        'success': True, 'batches': [{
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

# ============================================================
# Jenkins 集成 API
# ============================================================
import requests as _requests_nmap

@nmap_bp.route('/jenkins/execute', methods=['POST'])
@login_required
def jenkins_execute_nmap():
    """Jenkins 集成：执行 Nmap 扫描（支持 scan_id 或 script_name）"""
    data = request.get_json() or {}
    scan_id = data.get('scan_id', '').strip()
    scan_name = data.get('script_name', '').strip()
    target = data.get('target', '')
    callback_url = data.get('callback_url', '')
    prompt_template_id = data.get('prompt_template_id')

    if not scan_id and scan_name:
        from models import NmapScan
        rec = NmapScan.query.filter_by(name=scan_name).order_by(NmapScan.created_at.desc()).first()
        if not rec:
            rec = NmapScan.query.filter(NmapScan.name.like(f'{scan_name}%')).order_by(NmapScan.created_at.desc()).first()
        if rec:
            scan_id = rec.scan_id

    if not scan_id:
        return jsonify({'success': False, 'error': '请提供 scan_id'}), 400

    record = NmapScan.query.filter_by(scan_id=scan_id).first()
    if not record:
        # 检查是否已在执行中
        running_dup = NmapScan.query.filter_by(scan_id=scan_id).filter(NmapScan.status.in_(['running', 'pending'])).first()
        if running_dup:
            return jsonify({'success': False, 'error': '该扫描任务已在执行中，请等待完成'}), 409
        return jsonify({'success': False, 'error': '脚本不存在或未生成'}), 404

    script_path = record.script_path
    if not script_path or not os.path.exists(script_path):
        return jsonify({'success': False, 'error': '脚本文件不存在'}), 404

    target_stripped = (target or record.target or '').strip()
    url_match = re.match(r'^https?://([^:/]+)', target_stripped)
    if url_match:
        target_stripped = url_match.group(1)
    if not target_stripped:
        target_stripped = '127.0.0.1'

    scan_name = record.name
    nmap_path = Config.get_nmap_path()
    os.makedirs(NMAP_RESULTS_DIR, exist_ok=True)
    ts = datetime.now().strftime('%H%M%S%f')
    output_prefix = os.path.join(NMAP_RESULTS_DIR, f"{scan_name}_{scan_id}_{ts}")
    execution_id = f"{scan_name}_{scan_id}_{ts}"

    # 创建执行任务记录
    try:
        task = NmapTask(
            task_id=execution_id, task_name=scan_name, scan_id=scan_id,
            scan_name=record.name, target=target_stripped, status='running',
            nmap_args='-Pn --script ...',
            created_by=_get_user_id()
        )
        db.session.add(task)
        db.session.commit()
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': f'创建扫描任务失败: {e}'}), 500

    _cleanup_old_results()
    with _scan_store_lock:
        _scan_results_store[execution_id] = {
            'status': 'running', 'target': target_stripped,
            'prompt_template_id': prompt_template_id,
            'created_by': _get_user_id()
        }

    flask_app = current_app._get_current_object()

    def run_scan():
        import time as t
        start_time = t.time()
        return_code = None
        report_id = None
        try:
            command = [nmap_path, '-Pn', '--script', script_path, target_stripped, '-oA', output_prefix, '-T4']
            result = subprocess.run(command, capture_output=True, text=True, timeout=600)
            return_code = result.returncode
            elapsed = int(t.time() - start_time)
            xml_path = f"{output_prefix}.xml"
            xml_content = ''
            if os.path.exists(xml_path):
                try:
                    with open(xml_path, 'r', encoding='utf-8') as f:
                        xml_content = f.read()
                except Exception:
                    pass
            # 更新 NmapTask 并生成 NmapScanReport，使报告管理页面可见
            with flask_app.app_context():
                try:
                    task = NmapTask.query.filter_by(task_id=execution_id).first()
                    if task:
                        task.status = 'completed' if return_code == 0 else 'failed'
                        task.progress = 100
                        task.message = '扫描完成' if return_code == 0 else f'扫描失败 (exit {return_code})'
                        task.execution_time = elapsed
                        task.result_path = xml_path if os.path.exists(xml_path) else ''
                        task.result_content = xml_content[:100000]
                        db.session.commit()
                    report_created_by = _get_user_id() or (task.created_by if task else None)
                    report_id = str(uuid.uuid4())
                    scan_report = NmapScanReport(
                        report_id=report_id, scan_id=scan_id, scan_name=scan_name,
                        target=target or target_stripped,
                        report_type='nmap_scan',
                        file_name=os.path.basename(xml_path) if os.path.exists(xml_path) else '',
                        file_path=xml_path if os.path.exists(xml_path) else '',
                        file_size=os.path.getsize(xml_path) if os.path.exists(xml_path) else 0,
                        status='completed' if return_code == 0 else 'failed',
                        created_by=report_created_by
                    )
                    db.session.add(scan_report)
                    db.session.commit()
                except Exception as e:
                    db.session.rollback()
                    print(f'[WARN] NmapScanReport Jenkins create failed: {e}')
            with flask_app.app_context():
                with _scan_store_lock:
                    _scan_results_store[execution_id] = {
                        'status': 'completed' if return_code == 0 else 'failed',
                        'target': target_stripped,
                        'stdout': (result.stdout or '')[-5000:],
                        'elapsed': elapsed,
                        'exit_code': return_code,
                        'report_id': report_id
                    }
        except subprocess.TimeoutExpired:
            elapsed = int(t.time() - start_time)
            with flask_app.app_context():
                try:
                    task = NmapTask.query.filter_by(task_id=execution_id).first()
                    if task:
                        task.status = 'timeout'
                        task.progress = 100
                        task.message = '扫描超时（10分钟限制）'
                        task.execution_time = elapsed
                        db.session.commit()
                except Exception:
                    db.session.rollback()
            with flask_app.app_context():
                with _scan_store_lock:
                    _scan_results_store[execution_id] = {'status': 'timeout', 'target': target_stripped}
        except Exception as e:
            with flask_app.app_context():
                try:
                    task = NmapTask.query.filter_by(task_id=execution_id).first()
                    if task:
                        task.status = 'failed'
                        task.progress = 100
                        task.message = str(e)[:500]
                        db.session.commit()
                except Exception:
                    db.session.rollback()
            with flask_app.app_context():
                with _scan_store_lock:
                    _scan_results_store[execution_id] = {'status': 'error', 'target': target_stripped, 'message': str(e)}

    threading.Thread(target=run_scan, daemon=True).start()

    if callback_url:
        threading.Thread(target=_nmap_callback_poll, args=(execution_id, callback_url, flask_app), daemon=True).start()
        return jsonify({'success': True, 'execution_id': execution_id, 'status': 'received', 'message': '已提交，扫描完成后回调通知'})

    return jsonify({'success': True, 'execution_id': execution_id, 'status': 'received'})


def _nmap_callback_poll(execution_id, callback_url, flask_app):
    """后台轮询 Nmap 状态，完成后回调"""
    import time as t
    with flask_app.app_context():
        max_wait = 660  # Nmap subprocess.run timeout=600, slightly longer
        waited = 0
        while waited < max_wait:
            t.sleep(5)
            waited += 5
            with _scan_store_lock:
                task = _scan_results_store.get(execution_id, {})
            status = task.get('status', 'pending')
            if status in ('completed', 'failed', 'error', 'timeout'):
                try:
                    _requests_nmap.post(callback_url, json={
                        'event': 'scan_completed',
                        'execution_id': execution_id,
                        'status': status,
                        'stdout': task.get('stdout', '')[:2000],
                        'target': task.get('target', ''),
                        'elapsed': task.get('elapsed', 0),
                        'success': status == 'completed',
                    }, timeout=15)
                except Exception as e:
                    print(f'[WARN] Nmap Jenkins callback failed: {e}')
                break
        else:
            timeout_task = {}
            with _scan_store_lock:
                timeout_task = _scan_results_store.get(execution_id, {})
            final_status = timeout_task.get('status', 'pending')
            err_msg = f'Nmap callback poll timeout: waited {max_wait}s, final status={final_status}'
            print(f'[WARN] {err_msg}')
            try:
                _requests_nmap.post(callback_url, json={
                    'event': 'scan_completed',
                    'execution_id': execution_id,
                    'status': 'timeout',
                    'stdout': timeout_task.get('stdout', '')[:2000],
                    'target': timeout_task.get('target', ''),
                    'elapsed': timeout_task.get('elapsed', 0),
                    'success': False,
                    'error': err_msg
                }, timeout=15)
            except Exception as e:
                print(f'[WARN] Nmap Jenkins timeout callback failed: {e}')

@nmap_bp.route('/jenkins/api-test', methods=['POST'])
@login_required
def jenkins_api_test():
    """Jenkins 集成：Nmap 扫描 + AI 生成 API 测试建议"""
    data = request.get_json() or {}
    target = data.get('target', '').strip()
    callback_url = data.get('callback_url', '')
    if not target:
        return jsonify({'success': False, 'error': '请输入目标 URL'}), 400
    url_match = re.match(r'^https?://([^:/]+)', target)
    host = url_match.group(1) if url_match else target.split('/')[0]
    report_id = str(uuid.uuid4())
    with _scan_store_lock:
        _scan_results_store[report_id] = {'status': 'running', 'target': target}
    flask_app = current_app._get_current_object()
    def _run():
        with flask_app.app_context():
            try:
                nmap_result = subprocess.run(['nmap', '-Pn', '-sV', '--top-ports', '100', '-T4', host], capture_output=True, text=True, timeout=120)
                scan_output = (nmap_result.stdout or '')[:6000]
                if not scan_output:
                    with _scan_store_lock: _scan_results_store[report_id] = {'status': 'failed', 'message': 'Nmap scan empty'}
                    return
                ai = AIService.create()
                prompt = "根据 Nmap 扫描结果分析目标服务，生成 JMeter API 测试建议。扫描结果:\n" + scan_output
                result = ai.generate_text(prompt)
                content = result if isinstance(result, str) else result.get('content', '')
                report_file = os.path.join(Config.NMAP_API_DIR, f"api_{report_id[:8]}.md")
                os.makedirs(Config.NMAP_API_DIR, exist_ok=True)
                with open(report_file, 'w', encoding='utf-8') as f: f.write(content)
                # 持久化报告记录，使前端报告页面可见
                try:
                    api_report = NmapApiReport(
                        report_id=report_id,
                        target=target,
                        file_name=os.path.basename(report_file),
                        file_path=report_file,
                        file_size=len(content.encode('utf-8')),
                        content=content,
                        model_used=ai.get_config_from_db().get('model', '') if hasattr(ai, 'get_config_from_db') else '',
                        status='completed',
                        created_by=_get_user_id()
                    )
                    db.session.add(api_report)
                    db.session.commit()
                except Exception as db_err:
                    db.session.rollback()
                    print(f'[WARN] NmapApiReport save failed: {db_err}')
                with _scan_store_lock:
                    _scan_results_store[report_id] = {'status': 'completed', 'target': target, 'report_id': report_id, 'content': content[:3000]}
            except Exception as e:
                with _scan_store_lock: _scan_results_store[report_id]['status'] = 'failed'; _scan_results_store[report_id]['message'] = str(e)
    threading.Thread(target=_run, daemon=True).start()
    if callback_url:
        threading.Thread(target=lambda: _nmap_callback_poll(report_id, callback_url, flask_app), daemon=True).start()
        return jsonify({'success': True, 'report_id': report_id, 'status': 'received'})
    return jsonify({'success': True, 'report_id': report_id, 'status': 'received'})