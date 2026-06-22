import io
import tempfile
import csv
import subprocess
import pandas as pd
from flask import Blueprint, request, jsonify, g, Response, stream_with_context, current_app
import os
import sys
import uuid
import re
from datetime import datetime

# 添加项目根目录到路径
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config import Config
from services.ai_service import AIService
from models import db, ScriptGenerationHistory, JmeterScript, AiResponseLog
from api.auth import login_required

# 避免循环导入，直接从环境变量读取配置
def get_config_value(key, default_value):
    """从环境变量或配置文件获取配置值"""
    return os.environ.get(key, default_value)

script_bp = Blueprint('script', __name__)

def _get_user_id():
    try:
        return g.current_user.id if g.current_user else None
    except Exception:
        return None

def get_fresh_ai_service():
    """获取最新的 AI 服务实例（每次调用都创建新实例，自动选择模型类型）"""
    return AIService.create()


# ReDoS 防护：输入长度硬上限，防止攻击者构造超长字符串触发指数级回溯
_MAX_REQUIREMENT_LENGTH = 10 * 1024  # 10KB


def _detect_interface_count(requirement_text):
    """检测需求文本中的接口数量（规则判断，不用 AI）
    返回：0（无接口），1（单接口），>1（多接口）

    安全加固（P0）：
      - 对输入长度做 10KB 硬上限截断，阻断 ReDoS 攻击向量
      - 用简单字符串扫描替代高危嵌套量词正则（api_path），消除指数级回溯风险
    """
    # 截断超长输入，阻断 ReDoS 攻击面
    if len(requirement_text) > _MAX_REQUIREMENT_LENGTH:
        requirement_text = requirement_text[:_MAX_REQUIREMENT_LENGTH]

    endpoints = set()

    # 1. 匹配完整 http/https URL（含路径）
    url_pattern = re.compile(r'https?://[^\s,;，；\"\)]{1,2048}')
    for m in url_pattern.finditer(requirement_text):
        endpoints.add(m.group(0))

    # 2. 匹配 HTTP 方法 + 路径 组合（POST /api/login）
    method_path = re.compile(
        r'\b(GET|POST|PUT|DELETE|PATCH|HEAD|OPTIONS)\s+(/[\w.\-?&=/%#]{1,512})',
        re.IGNORECASE
    )
    for m in method_path.finditer(requirement_text):
        endpoints.add(m.group(2))

    # 3. 扫描独立 API 路径：至少两层深度，如 /api/login
    for line in requirement_text.split('\n'):
        line_stripped = line.strip()
        if not line_stripped or len(line_stripped) > 2048:
            continue
        # 去掉 URL scheme 前缀，只保留路径部分
        text = re.sub(r'https?://[^/\s]+', '', line_stripped)
        # 去除 host:port 前缀（如 localhost:8080/api/users）
        text = re.sub(r'\b[\w.\-]+:\d+', '', text)
        # 清理中文标点和常见分隔符
        for token in re.split(r'[\s,;，；]+', text):
            token = token.strip()
            if not token or token.startswith('//') or ' ' in token:
                continue
            # 提取以 / 开头、最多包含路径/参数的片段
            m = re.search(r'(/[\w.\-?&=/%#]{2,512})', token)
            if not m:
                continue
            p = m.group(1).rstrip(',;，；/')
            # 至少两层深度 /xxx/yyy
            if p.count('/') >= 2:
                endpoints.add(p)

    # 4. 归一化去重：去除末尾数字 ID 视为同一路径
    normalized = set()
    for ep in endpoints:
        # 优先使用方法+路径组合中的路径；完整 URL 则提取路径
        if re.match(r'https?://', ep):
            from urllib.parse import urlparse
            path = urlparse(ep).path
            if not path or path == '/':
                continue
        else:
            path = ep
        # 去除末尾 /:id 或 /123 等动态段作为归一化键
        norm = re.sub(r'/\d+$', '', path)
        norm = norm.rstrip('/')
        normalized.add(norm)

    # 过滤掉根路径和空路径
    normalized = {p for p in normalized if p and p != '/'}

    count = len(normalized)
    return count if count > 0 else (1 if endpoints else 0)


@script_bp.route('/generate', methods=['POST'])
@login_required
def generate_script():
    """AI 生成 JMeter 脚本（使用 ScriptGenerator 服务）"""
    from services.script_generator import ScriptGenerator
    start_time = datetime.now()

    try:
        data = request.get_json()
        requirement = data.get('requirement', '')
        script_name = data.get('name', f"script_{datetime.now().strftime('%Y%m%d_%H%M%S')}")
        description = data.get('description', '')
        prompt_template_id = data.get('prompt_template_id')

        # 1. 初始化生成器
        gen = ScriptGenerator(
            user_id=_get_user_id(),
            username=g.current_user.username if _get_user_id() else None
        )

        # 2. 校验输入
        requirement = gen.validate_input(requirement)

        # 3. 检查同名脚本
        if data.get('name'):
            script_dir = Config.SCRIPT_DIR
            if os.path.exists(script_dir):
                for f in os.listdir(script_dir):
                    if f.startswith(f"{script_name}_") and f.endswith('.jmx'):
                        return jsonify({'success': False, 'error': '有相同名称脚本存在，请修改脚本名称'}), 200

        script_id = data.get('script_id') or str(uuid.uuid4())

        # 4. 构建 Prompt
        prompt, interface_count = gen.build_prompt(requirement, prompt_template_id)

        # 5. AI 生成
        xml_content = gen.generate_xml(prompt)
        raw_xml = xml_content or ''

        # 6. 判断多块模式
        xml_blocks = re.findall(r'<jmeterTestPlan.*?</jmeterTestPlan>', raw_xml, re.DOTALL | re.IGNORECASE)
        multi_mode = len(xml_blocks) > 1
        if multi_mode:
            print(f"[INFO] 检测到 {len(xml_blocks)} 个 JMX 块，将分别处理")
        
        if not multi_mode:
            xml_content = gen.clean_xml(raw_xml)

        # 7. JMeter 验证 + 重试修正
        jmeter_bin = Config.get_jmeter_path()
        verified_blocks = gen.validate_and_fix(xml_content if not multi_mode else raw_xml, prompt, jmeter_bin)

        # 8. AI 日志
        _template_name = None
        if prompt_template_id:
            try:
                from models import PromptTemplate
                pt = PromptTemplate.query.get(int(prompt_template_id))
                if pt: _template_name = pt.name
            except: pass
        if not _template_name:
            _template_name = '未选择模板'

        raw_for_log = xml_content if not multi_mode else raw_xml
        _log_entry = gen.write_ai_log(
            script_id, prompt, raw_for_log,
            _template_name, script_name
        )

        # 9. 自动优化 Prompt 模板（最后一次重试仍失败时）
        if prompt_template_id:
            for _, v_ok, err_msg in verified_blocks:
                if not v_ok and err_msg:
                    gen.auto_optimize_prompt(prompt_template_id, err_msg)

        # 10. 持久化保存
        elapsed_ms = int((datetime.now() - start_time).total_seconds() * 1000)
        model_name = gen.ai_service.get_config_from_db().get('model', 'unknown')
        results = gen.save_scripts(
            verified_blocks, script_name, description, requirement,
            elapsed_ms, model_name
        )

        # 11. 更新日志终态
        all_ok = all(v for _, v, _ in verified_blocks)
        gen.finalize_ai_log(_log_entry, all_ok)

        if multi_mode:
            return jsonify({
                'success': True,
                'multiple': True,
                'count': len(results),
                'results': results
            })

        return jsonify({
            'success': True,
            'script_id': results[0]['script_id'],
            'name': results[0]['name'],
            'path': results[0]['path'],
            'content': results[0]['content'],
            'generation_time': results[0]['generation_time'],
            'created_at': results[0]['created_at']
        })

    except ValueError as e:
        return jsonify({'success': False, 'error': str(e)}), 400
    except Exception as e:
        # 记录失败
        try:
            hist = ScriptGenerationHistory(
                script_id=script_id if 'script_id' in locals() else str(uuid.uuid4()),
                name=f"{script_name}_{script_id}.jmx" if 'script_id' in locals() else 'unknown',
                requirement=requirement[:255] if 'requirement' in locals() else '',
                status='failed',
                error_message=str(e)
            )
            db.session.add(hist)
            db.session.commit()
        except: pass
        return jsonify({'success': False, 'error': str(e)}), 500

@script_bp.route('/history', methods=['GET'])
def get_generation_history():
    """获取最近生成记录（最近10条）"""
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
    """获取脚本列表（支持模糊搜索，合并数据库字段）"""
    try:
        keyword = request.args.get('keyword', '').strip()
        scripts = []
        script_dir = Config.SCRIPT_DIR

        # 从数据库查询脚本元数据（仅取必要字段）
        db_scripts = {}
        cols = (JmeterScript.script_id, JmeterScript.description, JmeterScript.model_used,
                JmeterScript.created_by, JmeterScript.file_size, JmeterScript.status)
        for row in JmeterScript.query.with_entities(*cols).all():
            (sid, desc, model, cb, fsize, st) = row
            db_scripts[sid] = {
                'description': desc or '',
                'model_used': model or '未知',
                'created_by': cb,
                'file_size': fsize or 0,
                'status': st
            }

        # 仅查询相关的用户，建立 id -> username 映射
        from models import User
        user_map = {}
        unique_cb = set(db_scripts[s]['created_by'] for s in db_scripts if db_scripts[s].get('created_by'))
        if unique_cb:
            for u in User.query.filter(User.id.in_(unique_cb)).with_entities(User.id, User.username).all():
                user_map[u.id] = u.username

        if os.path.exists(script_dir):
            for filename in os.listdir(script_dir):
                if filename.endswith('.jmx'):
                    # 模糊搜索：匹配文件名
                    if keyword:
                        if keyword.lower() not in filename.lower():
                            continue
                    file_path = os.path.join(script_dir, filename)
                    stat_info = os.stat(file_path)
                    created_time = stat_info.st_ctime
                    script_id = filename.replace('.jmx', '').rsplit('_', 1)[-1] if '_' in filename else filename.replace('.jmx', '')
                    db_meta = db_scripts.get(script_id, {})

                    created_by_id = db_meta.get('created_by')
                    scripts.append({
                        'name': filename,
                        'description': db_meta.get('description', ''),
                        'path': file_path,
                        'size': db_meta.get('file_size') or os.path.getsize(file_path),
                        'model_used': db_meta.get('model_used', '未知'),
                        'created_by': created_by_id or '-',
                        'created_by_name': user_map.get(created_by_id, '-') if created_by_id else '-',
                        'modified': datetime.fromtimestamp(os.path.getmtime(file_path)).isoformat(),
                        'created_at': datetime.fromtimestamp(created_time).isoformat(),
                        'script_id': script_id,
                        'status': db_meta.get('status', '')
                    })

        # 按修改时间倒序排列
        scripts.sort(key=lambda x: x['modified'], reverse=True)

        return jsonify({'success': True, 'scripts': scripts, 'total': len(scripts)})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@script_bp.route('/<script_id>', methods=['GET'])
def get_script(script_id):
    """获取脚本内容"""
    try:
        script_dir = Config.SCRIPT_DIR
        # 查找脚本文件
        script_file = None
        suffix = f"_{script_id}.jmx"
        if os.path.exists(script_dir):
            for filename in os.listdir(script_dir):
                if filename.endswith(suffix):
                    script_file = os.path.join(script_dir, filename)
                    break

        if not script_file or not os.path.exists(script_file):
            return jsonify({'success': False, 'error': '脚本不存在'}), 404

        with open(script_file, 'r', encoding='utf-8') as f:
            content = f.read()

        return jsonify({
            'success': True,
            'script_id': script_id,
            'content': content
        })

    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@script_bp.route('/<script_id>', methods=['PUT'])
@login_required
def update_script(script_id):
    """更新脚本内容"""
    try:
        data = request.get_json()
        new_name = data.get('name', '')
        content = data.get('content', '')
        description = data.get('description')

        if not content:
            return jsonify({'success': False, 'error': '脚本内容不能为空'}), 400

        script_dir = Config.SCRIPT_DIR
        script_file = None
        old_path = None
        suffix = f"_{script_id}.jmx"
        if os.path.exists(script_dir):
            for filename in os.listdir(script_dir):
                if filename.endswith(suffix):
                    old_path = os.path.join(script_dir, filename)
                    break

        if not old_path or not os.path.exists(old_path):
            return jsonify({'success': False, 'error': '脚本不存在'}), 404

        if new_name:
            new_path = os.path.join(script_dir, f"{new_name}_{script_id}.jmx")
        else:
            new_path = old_path

        with open(new_path, 'w', encoding='utf-8') as f:
            f.write(content)

        if new_path != old_path:
            os.remove(old_path)

        record = JmeterScript.query.filter_by(script_id=script_id).first()
        if record:
            record.name = os.path.basename(new_path) if new_name else record.name
            if description is not None:
                record.description = description
            record.content = content
            record.file_path = new_path
            record.file_size = os.path.getsize(new_path)
            db.session.commit()

        return jsonify({'success': True, 'message': '脚本已更新', 'path': new_path, 'name': os.path.basename(new_path)})

    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@script_bp.route('/<script_id>', methods=['DELETE'])
@login_required
def delete_script(script_id):
    """删除脚本（同步删除文件与 DB 记录）"""
    try:
        script_dir = Config.SCRIPT_DIR
        script_file = None
        suffix = f"_{script_id}.jmx"
        if os.path.exists(script_dir):
            for filename in os.listdir(script_dir):
                if filename.endswith(suffix):
                    script_file = os.path.join(script_dir, filename)
                    break

        if script_file and os.path.exists(script_file):
            os.remove(script_file)

        # 同步删除 DB 记录，防止孤立行
        db_record = JmeterScript.query.filter_by(script_id=script_id).first()
        if db_record:
            db.session.delete(db_record)
            db.session.commit()

        if script_file:
            return jsonify({'success': True, 'message': '脚本已删除'})
        else:
            return jsonify({'success': False, 'error': '脚本不存在'}), 404

    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500


@script_bp.route('/import', methods=['POST'])
@login_required
def import_script():
    """导入 JMeter 脚本文件（支持 .jmx 上传或 XML 内容粘贴）"""
    try:
        # 检查是否有文件上传
        if 'file' in request.files:
            file = request.files['file']
            if not file.filename:
                return jsonify({'success': False, 'error': '请选择要上传的文件'}), 400

            # 验证文件类型
            if not file.filename.lower().endswith('.jmx'):
                return jsonify({'success': False, 'error': '仅支持 .jmx 格式的 JMeter 脚本文件'}), 400

            # 读取文件内容
            content = file.read().decode('utf-8')
            script_name = os.path.splitext(file.filename)[0]
        elif request.is_json:
            data = request.get_json()
            content = data.get('content', '')
            script_name = data.get('name', f'import_{datetime.now().strftime("%Y%m%d_%H%M%S")}')

            if not content:
                return jsonify({'success': False, 'error': '脚本内容不能为空'}), 400
        else:
            return jsonify({'success': False, 'error': '请上传 .jmx 文件或提供脚本内容'}), 400

        # 验证是否为有效的 JMeter 脚本（简单校验）
        if '<jmeterTestPlan' not in content:
            return jsonify({'success': False, 'error': '不是有效的 JMeter 脚本文件，缺少 jmeterTestPlan 根节点'}), 400

        # 检查同名脚本
        script_dir = Config.SCRIPT_DIR
        if os.path.exists(script_dir):
            for f in os.listdir(script_dir):
                if f.startswith(f"{script_name}_") and f.endswith('.jmx'):
                    return jsonify({'success': False, 'error': '有相同名称脚本存在，请修改脚本名称'}), 200

        # 清理内容
        try:
            content = _clean_xml_content(content)
        except ValueError as e:
            return jsonify({'success': False, 'error': f'脚本内容格式无效: {str(e)}'}), 400

        # 保存脚本
        script_id = str(uuid.uuid4())
        os.makedirs(script_dir, exist_ok=True)
        script_path = os.path.join(script_dir, f'{script_name}_{script_id}.jmx')

        with open(script_path, 'w', encoding='utf-8') as f:
            f.write(content)

        # 同步写入 jmeter_scripts 表
        jmeter_record = JmeterScript(
            script_id=script_id,
            name=f'{script_name}_{script_id}.jmx',
            file_path=script_path,
            file_size=len(content.encode('utf-8')),
            created_by=_get_user_id()
        )
        db.session.add(jmeter_record)
        db.session.commit()

        return jsonify({
            'success': True,
            'message': '脚本导入成功',
            'script_id': script_id,
            'name': script_name,
            'path': script_path,
            'size': len(content.encode('utf-8')),
            'created_at': datetime.now().isoformat()
        })

    except Exception as e:
        return jsonify({'success': False, 'error': f'导入失败: {str(e)}'}), 500


@script_bp.route('/export/<script_id>', methods=['GET'])
def export_script(script_id):
    """导出单个脚本（返回下载）"""
    try:
        from flask import send_file

        script_dir = Config.SCRIPT_DIR
        script_file = None
        script_filename = None
        suffix = f"_{script_id}.jmx"

        if os.path.exists(script_dir):
            for filename in os.listdir(script_dir):
                if filename.endswith(suffix):
                    script_file = os.path.join(script_dir, filename)
                    script_filename = filename
                    break

        if not script_file or not os.path.exists(script_file):
            return jsonify({'success': False, 'error': '脚本不存在'}), 404

        return send_file(
            script_file,
            as_attachment=True,
            download_name=script_filename,
            mimetype='application/xml'
        )

    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@script_bp.route('/export/batch', methods=['POST'])
def export_scripts_batch():
    """批量导出脚本（打包为 zip）"""
    try:
        import zipfile
        import io

        data = request.get_json() or {}
        script_ids = data.get('script_ids', [])

        script_dir = Config.SCRIPT_DIR

        # 如果没有指定 ID，则导出全部
        if not script_ids:
            if os.path.exists(script_dir):
                for filename in os.listdir(script_dir):
                    if filename.endswith('.jmx'):
                        # 从文件名中提取 script_id (最后一个 _ 后到 .jmx 之前)
                        parts = filename.replace('.jmx', '').rsplit('_', 1)
                        if len(parts) == 2:
                            script_ids.append(parts[1])
                        else:
                            script_ids.append(filename)

        if not script_ids:
            return jsonify({'success': False, 'error': '没有可导出的脚本'}), 400

        # 创建 ZIP 文件
        zip_buffer = io.BytesIO()
        exported_count = 0

        with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zf:
            for sid in script_ids:
                found = False
                sid_suffix = f"_{sid}.jmx"
                if os.path.exists(script_dir):
                    for filename in os.listdir(script_dir):
                        if filename.endswith(sid_suffix):
                            file_path = os.path.join(script_dir, filename)
                            if os.path.exists(file_path):
                                zf.write(file_path, filename)
                                exported_count += 1
                                found = True
                                break
                if not found:
                    # 尝试直接用 ID 作为文件名查找
                    alt_path = os.path.join(script_dir, f'{sid}.jmx')
                    if os.path.exists(alt_path):
                        zf.write(alt_path, f'{sid}.jmx')
                        exported_count += 1

        zip_buffer.seek(0)

        from flask import send_file
        return send_file(
            zip_buffer,
            mimetype='application/zip',
            as_attachment=True,
            download_name=f'jmeter_scripts_{datetime.now().strftime("%Y%m%d_%H%M%S")}.zip'
        )

    except Exception as e:
        return jsonify({'success': False, 'error': f'批量导出失败: {str(e)}'}), 500

MAX_FILE_SIZE = 3 * 1024 * 1024  # 3MB

@script_bp.route('/parse-file', methods=['POST'])
def parse_file():
    """解析上传的需求文件，提取文本内容"""
    try:
        if 'file' not in request.files:
            return jsonify({'success': False, 'error': '请上传文件'}), 400

        file = request.files['file']
        if not file.filename:
            return jsonify({'success': False, 'error': '文件名为空'}), 400

        ext = os.path.splitext(file.filename)[1].lower()
        content = ''
        raw = file.read()
        if len(raw) > MAX_FILE_SIZE:
            return jsonify({'success': False, 'error': '文件大小超过 3MB 限制'}), 400

        if ext in ('.xlsx', '.xltx', '.xltm'):
            buf = io.BytesIO(raw)
            dfs = pd.read_excel(buf, sheet_name=None, dtype_backend='numpy_nullable')
            for sheet_name, sheet_df in dfs.items():
                content += f'[Sheet: {sheet_name}]\n'
                for col in sheet_df.columns:
                    content += f'{col}\t'
                content += '\n'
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
            # auto-detect and normalize delimiter
            try:
                lines = content.splitlines()
                if lines:
                    dialect = csv.Sniffer().sniff(lines[0], delimiters=',;\t')
                    if dialect.delimiter != ',':
                        reader = csv.reader(lines, delimiter=dialect.delimiter)
                        out_lines = []
                        for row in reader:
                            out_lines.append(','.join(row))
                        content = '\n'.join(out_lines)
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
        print(f"[parse-file error] {e}", file=sys.stderr)
        import traceback
        traceback.print_exc()
        return jsonify({'success': False, 'error': '文件解析失败，请检查文件格式是否正确'}), 500

def _clean_xml_content(content):
    """清理 AI 返回的 XML 内容"""
    import re

    # 移除 markdown 代码块标记
    content = re.sub(r'^```xml\s*', '', content, flags=re.MULTILINE)
    content = re.sub(r'^```\s*', '', content, flags=re.MULTILINE)
    content = re.sub(r'```\s*$', '', content, flags=re.MULTILINE)

    # 移除 XML 声明之外的前导内容
    lines = content.split('\n')
    xml_start = 0
    for i, line in enumerate(lines):
        if '<?xml' in line or '<jmeterTestPlan' in line:
            xml_start = i
            break

    content = '\n'.join(lines[xml_start:])

    # 确保有 XML 声明
    if content.strip() and not content.strip().startswith('<?xml'):
        content = '<?xml version="1.0" encoding="UTF-8"?>\n' + content

    # 修复 AI 常见的 XML 属性值缺少引号问题
    # JMeter 常见布尔属性: enabled=true/false
    content = re.sub(r'(\benabled\s*)=\s*(true|false)(?=[\s>/])', r'\1="\2"', content)

    # 验证包含 JMeter 根节点
    if '<jmeterTestPlan' not in content:
        raise ValueError('生成的脚本缺少 jmeterTestPlan 根节点')

    # 验证 XML 格式正确性
    try:
        import xml.etree.ElementTree as ET
        ET.fromstring(content)
    except ET.ParseError as e:
        raise ValueError(f'生成的 XML 格式无效: {str(e)}')

    return content.strip()


def _get_prompt_template(interface_count, prompt_template_id=None):
    """获取 Prompt 模板，优先从数据库读取，并附加历史优化建议"""
    extra_fixes = ''
    if prompt_template_id:
        try:
            from models import PromptTemplate
            import json
            pt_id = int(prompt_template_id)
            pt = PromptTemplate.query.get(pt_id)
            if pt and pt.content:
                if pt.fixes:
                    try:
                        fixes = json.loads(pt.fixes)
                        if fixes:
                            extra_fixes = '\n\n## 历史优化建议（基于之前生成失败的分析）\n' + '\n'.join(fixes)
                    except:
                        pass
                return pt.content + extra_fixes
        except Exception:
            pass

    if interface_count == 1:
        return """请严格按照以下 5 个标准步骤，为我生成一个 JMeter 5.6.3 版本的完整测试计划 XML 脚本。

## 需求描述

{requirement}

## 输出要求
1. 只返回 XML 内容，不要包含任何 markdown 代码块标记
2. 每个步骤的组件都必须包含，且配置完整
3. ResultCollector 的 saveConfig 使用标准 SampleSaveConfiguration 格式

直接输出 XML 内容："""
    else:
        return """请严格按照以下 5 个标准步骤，为我生成一个 JMeter 5.6.3 版本的多接口性能测试计划 XML 脚本。

## 需求描述

{requirement}

## 输出要求
1. 只返回 XML 内容，不要包含任何 markdown 代码块标记
2. 每个步骤的组件都必须包含，且配置完整
3. 多接口时注意添加 JSON Post Processor 或 Regular Expression Extractor 进行变量提取
4. ResultCollector 的 saveConfig 使用标准 SampleSaveConfiguration 格式

直接输出 XML 内容："""


@script_bp.route('/batch-generate', methods=['POST'])
@login_required
def batch_generate():
    """批量生成 JMeter 脚本（DB 持久化）"""
    data = request.get_json() or {}
    requirements = data.get('requirements', [])
    name = data.get('name', f"批量生成_{datetime.now().strftime('%m%d %H:%M')}")
    if not requirements or not isinstance(requirements, list):
        return jsonify({'success': False, 'error': '请提供需求列表（1~50条）'}), 400
    if len(requirements) > 50:
        return jsonify({'success': False, 'error': '最多支持50条'}), 400

    batch_id = f"jmeter_gen_{datetime.now().strftime('%H%M%S%f')}"
    flask_app = current_app._get_current_object()

    import json as _json
    from models import BatchJob
    job = BatchJob(
        id=batch_id, name=name, status='running', total=len(requirements), current=0,
        scripts_json=_json.dumps(requirements), results_json=_json.dumps([]),
        created_by=_get_user_id())
    db.session.add(job)
    db.session.commit()

    import threading
    threading.Thread(target=_gen_dequeue_and_run, args=(batch_id, flask_app), daemon=True).start()
    return jsonify({'success': True, 'batch_id': batch_id, 'total': len(requirements), 'name': name})


def _gen_dequeue_and_run(batch_id, flask_app):
    """后台线程：逐个从队列取需求生成脚本，每步写 DB"""
    import json as _json
    from models import BatchJob
    results = []
    with flask_app.app_context():
        job = db.session.get(BatchJob, batch_id)
        created_by = job.created_by if job else None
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
            result = _generate_single_req(req, flask_app, created_by=created_by)
            results.append(result)

            job.current += 1
            job.results_json = _json.dumps(results)
            job.last_heartbeat = datetime.now()
            db.session.commit()


def _generate_single_req(req, flask_app, created_by=None):
    """在 flask_app 上下文中生成单个脚本，返回 dict"""
    req_name = req.get('name', f"script_{datetime.now().strftime('%H%M%S%f')}")
    req_requirement = req.get('requirement', '')
    req_desc = req.get('description', '')

    if not req_requirement:
        return {'name': req_name, 'status': 'failed', 'error': '需求为空'}

    with flask_app.app_context():
        _log_entry = None
        try:
            openai_service = AIService.create()
            model_used = openai_service.get_config_from_db().get('model', 'unknown')
            script_id = str(uuid.uuid4())
            start_time = datetime.now()

            # 构建 prompt（复用 generate_script 的逻辑）
            interface_count = _detect_interface_count(req_requirement)
            if interface_count < 1:
                return {'name': req_name, 'status': 'failed', 'error': '需求不足，无法检测接口'}

            if interface_count == 1:
                prompt_template = _get_prompt_template(1)
                prompt = prompt_template.replace('{requirement}', req_requirement)
            else:
                prompt_template = _get_prompt_template(interface_count)
                prompt = prompt_template.replace('{requirement}', req_requirement)

            raw = openai_service.generate_text(prompt)

            # 写入 AI 响应日志（与 /generate 端点保持一致）
            try:
                _log_entry = AiResponseLog(
                    platform='jmeter',
                    req_type='generate',
                    req_id=script_id,
                    req_prompt=prompt,
                    resp_content=raw.encode('utf-8') if raw else None,
                    model=model_used,
                    script_name=req_name,
                    created_by=created_by
                )
                db.session.add(_log_entry)
                db.session.commit()
            except Exception as ex:
                db.session.rollback()
                print(f"[WARN] AiResponseLog batch-gen write failed: {ex}")

            xml_content = _clean_xml_content(raw)

            # 保存文件
            script_dir = Config.SCRIPT_DIR
            os.makedirs(script_dir, exist_ok=True)
            script_path = os.path.join(script_dir, f"{req_name}_{script_id}.jmx")
            with open(script_path, 'w', encoding='utf-8') as f:
                f.write(xml_content)

            file_size = os.path.getsize(script_path)
            elapsed_ms = int((datetime.now() - start_time).total_seconds() * 1000)

            # 写入 DB
            history = ScriptGenerationHistory(
                script_id=script_id, name=f"{req_name}_{script_id}.jmx",
                requirement=req_requirement[:255], model_used=model_used,
                file_size=file_size, generation_time=elapsed_ms, status='success')
            jmeter_rec = JmeterScript(
                script_id=script_id, name=f"{req_name}_{script_id}.jmx",
                description=req_desc, file_path=script_path, file_size=file_size,
                model_used=model_used, generation_time=elapsed_ms,
                created_by=created_by)
            db.session.add(history)
            db.session.add(jmeter_rec)
            db.session.commit()

            # 更新 AiResponseLog 终态
            if _log_entry:
                _log_entry.status = 'success'
                db.session.commit()

            return {'script_id': script_id, 'name': req_name, 'status': 'completed',
                    'path': script_path, 'generation_time': elapsed_ms}
        except Exception as e:
            if _log_entry:
                try:
                    _log_entry.status = 'failed'
                    _log_entry.error_message = str(e)
                    db.session.commit()
                except:
                    db.session.rollback()
            try:
                db.session.rollback()
            except:
                pass
            return {'name': req_name, 'status': 'failed', 'error': str(e)}


@script_bp.route('/generate/stream', methods=['POST'])
@login_required
def generate_script_stream():
    """流式生成已废弃，使用 /generate 替代"""
    import json as _json
    return Response(
        f"data: {_json.dumps({'type': 'error', 'error': '流式接口已废弃，请使用普通生成'}, ensure_ascii=False)}\n\n",
        mimetype='text/event-stream')


@script_bp.route('/batch-result/<batch_id>', methods=['GET'])
def batch_gen_result(batch_id):
    """从 DB 读取批量生成进度"""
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


@script_bp.route('/batch-stop/<batch_id>', methods=['POST'])
@login_required
def batch_gen_stop(batch_id):
    """停止批量生成"""
    from models import BatchJob
    job = db.session.get(BatchJob, batch_id)
    if not job:
        return jsonify({'success': False, 'error': 'batch不存在'}), 404
    if job.status != 'running':
        return jsonify({'success': False, 'error': f'状态是{job.status}'}), 400
    job.status = 'stopped'
    db.session.commit()
    return jsonify({'success': True, 'message': '已停止'})


@script_bp.route('/batch-list', methods=['GET'])
def batch_gen_list():
    """列出所有批量生成任务（最近 50 条）"""
    from models import BatchJob
    import json as _json
    jobs = BatchJob.query.filter(BatchJob.id.like('jmeter_gen_%')).order_by(BatchJob.created_at.desc()).limit(50).all()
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
