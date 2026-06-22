
from flask import Blueprint, request, jsonify
import os
import sys

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services.ai_service import AIService
from config import Config

analyze_bp = Blueprint('analyze', __name__)

def get_fresh_ai_service():
    """获取 AI 服务实例，未配置 API Key 时返回 None"""
    try:
        return AIService.create()
    except Exception as e:
        from flask import current_app
        current_app.logger.warning(f"AI服务初始化失败: {e}")
        return None

@analyze_bp.route('/script', methods=['POST'])
def analyze_script():
    """分析 Playwright 脚本"""
    try:
        data = request.get_json()
        script_id = data.get('script_id')

        if not script_id:
            return jsonify({'success': False, 'error': '请提供脚本ID'}), 400

        # 查找脚本文件
        script_file = None
        for filename in os.listdir(Config.SCRIPT_DIR):
            if script_id in filename and filename.endswith('.jmx'):
                script_file = os.path.join(Config.SCRIPT_DIR, filename)
                break

        if not script_file or not os.path.exists(script_file):
            return jsonify({'success': False, 'error': '脚本不存在'}), 404

        # 读取脚本内容
        with open(script_file, 'r', encoding='utf-8') as f:
            script_content = f.read()

        # AI 分析
        prompt = f"""{script_content}\n\n请作为UI测试专家，分析以上 Playwright 脚本，并提供以下分析：\n1. 脚本结构概述（包含哪些组件）\n2. 参数化识别（哪些地方需要参数化）\n3. 关联点识别（哪些地方需要提取关联数据）\n4. 性能优化建议\n5. 潜在问题与风险\n\n请用中文输出，格式清晰。"""

        ai_svc = get_fresh_ai_service()
        if ai_svc is None:
            return jsonify({'success': False, 'error': 'API Key 未配置，请在系统设置中配置 API Key'}), 503

        analysis = ai_svc.generate_text(prompt)

        return jsonify({
            'success': True,
            'script_id': script_id,
            'analysis': analysis
        })

    except Exception as e:
        err_msg = str(e)
        if 'API Key' in err_msg and ('\u672a\u914d\u7f6e' in err_msg or '\u65e0\u6548' in err_msg):
            return jsonify({'success': False, 'error': err_msg}), 503
        return jsonify({'success': False, 'error': err_msg}), 500

@analyze_bp.route('/security', methods=['POST'])
def analyze_security():
    """安全代码分析"""
    try:
        data = request.get_json()
        code_content = data.get('code', '')
        file_path = data.get('file_path')

        # 如果提供了文件路径，读取文件
        if file_path and not code_content:
            full_path = os.path.join(Config.BASE_DIR, file_path)
            if os.path.exists(full_path):
                with open(full_path, 'r', encoding='utf-8') as f:
                    code_content = f.read()
            else:
                return jsonify({'success': False, 'error': '文件不存在'}), 404

        if not code_content:
            return jsonify({'success': False, 'error': '请提供代码内容或文件路径'}), 400

        ai_svc = get_fresh_ai_service()
        if ai_svc is None:
            return jsonify({'success': False, 'error': 'API Key 未配置，请在系统设置中配置 API Key'}), 503

        # AI 安全分析
        prompt = f"""{code_content}\n\n请作为安全架构师，分析以上代码的安全性，并提供：\n1. 安全漏洞识别（如 SQL 注入、XSS、敏感信息泄露等）\n2. 代码质量评估\n3. 安全加固建议\n4. 合规性检查（如密码硬编码、API 密钥暴露等）\n5. 风险等级评估（高/中/低）\n\n请用中文输出，格式清晰专业。"""

        security_report = ai_svc.generate_text(prompt)

        return jsonify({
            'success': True,
            'security_report': security_report
        })

    except Exception as e:
        err_msg = str(e)
        if 'API Key' in err_msg and ('未配置' in err_msg or '无效' in err_msg):
            return jsonify({'success': False, 'error': err_msg}), 503
        return jsonify({'success': False, 'error': err_msg}), 500

@analyze_bp.route('/code', methods=['POST'])
def analyze_code():
    """通用代码分析"""
    try:
        data = request.get_json()
        code = data.get('code', '')
        language = data.get('language', 'python')

        if not code:
            return jsonify({'success': False, 'error': '请提供代码内容'}), 400

        prompt = f"""请分析以下 {language} 代码：\n\n```{language}\n{code}\n```\n\n请提供：\n1. 代码功能概述\n2. 代码质量评估\n3. 潜在问题与 Bug\n4. 优化建议\n5. 最佳实践建议\n\n请用中文输出。"""

        ai_svc = get_fresh_ai_service()
        if ai_svc is None:
            return jsonify({'success': False, 'error': 'API Key 未配置，请在系统设置中配置 API Key'}), 503

        analysis = ai_svc.generate_text(prompt)

        return jsonify({
            'success': True,
            'language': language,
            'analysis': analysis
        })

    except Exception as e:
        err_msg = str(e)
        if 'API Key' in err_msg and ('未配置' in err_msg or '无效' in err_msg):
            return jsonify({'success': False, 'error': err_msg}), 503
        return jsonify({'success': False, 'error': err_msg}), 500
