from flask import Blueprint, jsonify
import os
import sys
from datetime import datetime

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config import Config

health_bp = Blueprint('health', __name__)

@health_bp.route('/health', methods=['GET'])
def health():
    """健康检查接口"""
    checks = {
        'status': 'healthy',
        'timestamp': datetime.now().isoformat(),
        'version': '1.0.0',
        'checks': {}
    }

    # 检查目录权限
    try:
        for dir_name, dir_path in [
            ('scripts', Config.SCRIPT_DIR),
            ('reports', Config.REPORT_DIR),
            ('data', Config.DATA_DIR),
            ('logs', Config.LOG_DIR)
        ]:
            os.makedirs(dir_path, exist_ok=True)
            if not os.access(dir_path, os.W_OK):
                raise PermissionError(f'{dir_path} 不可写')
            checks['checks'][dir_name] = {'status': 'ok', 'path': dir_path}
    except Exception as e:
        checks['checks']['storage'] = {'status': 'error', 'message': str(e)}
        checks['status'] = 'degraded'

    # 检查 Playwright
    playwright_exists = os.path.exists(Config.PLAYWRIGHT_PATH)
    checks['checks']['playwright'] = {
        'status': 'ok' if playwright_exists else 'warning',
        'path': Config.PLAYWRIGHT_PATH,
        'exists': playwright_exists
    }

    return jsonify(checks)

@health_bp.route('/ready', methods=['GET'])
def ready():
    """就绪检查"""
    return jsonify({'ready': True})
