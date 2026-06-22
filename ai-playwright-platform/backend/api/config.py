from flask import Blueprint, request, jsonify
import os
import sys
import requests
from datetime import datetime

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

def get_config_value(key, default_value):
    return os.environ.get(key, default_value)

DB_CONFIG_FILE = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    'storage', 'db_config.json'
)

def load_db_config():
    try:
        if os.path.exists(DB_CONFIG_FILE):
            with open(DB_CONFIG_FILE, 'r', encoding='utf-8') as f:
                import json
                config = json.load(f)
                if 'password' in config and config['password']:
                    config['password_masked'] = '*' * len(config['password'])
                return config
    except Exception as e:
        print(f'[WARN] 加载数据库配置失败: {e}')
    return None

def save_db_config(config):
    try:
        os.makedirs(os.path.dirname(DB_CONFIG_FILE), exist_ok=True)
        with open(DB_CONFIG_FILE, 'w', encoding='utf-8') as f:
            import json
            json.dump(config, f, ensure_ascii=False, indent=2)
        return True
    except Exception as e:
        print(f'[ERROR] 保存数据库配置失败: {e}')
        return False

config_bp = Blueprint('config', __name__)

@config_bp.route('/test/openai', methods=['POST'])
def test_openai_connection():
    """测试 AI 服务连接"""
    try:
        from services.ai_service import AIService
        data = request.get_json()
        api_key = data.get('api_key', get_config_value('OPENAI_API_KEY', ''))
        base_url = data.get('base_url', get_config_value('OPENAI_BASE_URL', 'https://dashscope.aliyuncs.com/compatible-mode/v1'))
        model = data.get('model', get_config_value('MODEL', 'deepseek-v4-pro'))
        model_type = data.get('model_type', get_config_value('AI_MODEL_TYPE', 'openai_compatible'))

        if not api_key or api_key == '***masked***' and model_type != 'ollama':
            return jsonify({'success': False, 'connected': False, 'error': 'API Key 不能为空', 'error_type': 'missing_api_key'}), 400

        providers = {
            'openai_compatible': 'OpenAI 兼容',
            'dashscope': 'DashScope',
            'ollama': 'Ollama',
            'qianfan': '千帆',
            'zhipu': '智谱',
        }
        provider_name = providers.get(model_type, 'OpenAI 兼容')

        from services.ai_service import OpenAICompatibleService, DashScopeService, OllamaService, QianFanService, ZhiPuService
        cls_map = {
            'openai_compatible': OpenAICompatibleService,
            'dashscope': DashScopeService,
            'ollama': OllamaService,
            'qianfan': QianFanService,
            'zhipu': ZhiPuService,
        }
        svc_cls = cls_map.get(model_type, OpenAICompatibleService)
        svc = svc_cls()
        test_config = {
            'api_key': api_key,
            'base_url': base_url,
            'model': model,
            'timeout': 30,
            'model_type': model_type,
        }
        svc._test_config = test_config

        result = svc.generate_text('Hi, reply with just "OK".', temperature=0.1)
        return jsonify({
            'success': True,
            'connected': True,
            'message': f'{provider_name} 连接成功',
            'model': model,
            'model_type': model_type,
            'response_preview': result[:100] if result else '',
        })

    except requests.exceptions.ConnectTimeout:
        return jsonify({'success': False, 'connected': False, 'error': '连接超时：无法连接到服务器', 'error_type': 'connection_timeout'}), 400
    except requests.exceptions.ReadTimeout:
        return jsonify({'success': False, 'connected': False, 'error': '读取超时：服务器响应时间过长', 'error_type': 'read_timeout'}), 400
    except requests.exceptions.ConnectionError:
        return jsonify({'success': False, 'connected': False, 'error': '连接失败：无法建立网络连接', 'error_type': 'connection_error'}), 400
    except requests.exceptions.RequestException as e:
        return jsonify({'success': False, 'connected': False, 'error': f'请求异常：{str(e)}', 'error_type': 'request_error'}), 400
    except Exception as e:
        return jsonify({'success': False, 'connected': False, 'error': f'测试失败：{str(e)}', 'error_type': 'internal_error'}), 500

@config_bp.route('/save/openai', methods=['POST'])
def save_openai_config():
    try:
        data = request.get_json()
        api_key = data.get('api_key', '')
        model_type = data.get('model_type', 'openai_compatible')
        if (not api_key or api_key == '***masked***') and model_type != 'ollama':
            return jsonify({'success': False, 'error': 'API Key 不能为空'}), 400
        from models import SystemConfig, db
        config_items = {
            'openai_api_key': data.get('api_key', ''),
            'openai_base_url': data.get('base_url', ''),
            'openai_model': data.get('model', ''),
            'openai_timeout': str(data.get('timeout', 120)),
            'openai_model_type': data.get('model_type', 'openai_compatible'),
        }
        for key, value in config_items.items():
            existing = SystemConfig.query.filter_by(config_key=key).first()
            if existing:
                existing.config_value = value
                existing.updated_at = datetime.now()
            else:
                db.session.add(SystemConfig(config_key=key, config_value=value, category='openai'))
        db.session.commit()
        return jsonify({'success': True, 'message': 'OpenAI 配置已保存'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': f'保存失败：{str(e)}'}), 500

@config_bp.route('/test/playwright', methods=['POST'])
def test_playwright_path():
    try:
        data = request.get_json()
        playwright_path = data.get('playwright_path', get_config_value('PLAYWRIGHT_PATH', '/usr/local/bin/playwright'))

        if not playwright_path:
            return jsonify({'success': False, 'valid': False, 'error': 'Playwright 路径不能为空', 'error_type': 'missing_path'}), 400

        # 智能路径解析：如果用户填的是目录，自动拼接 bin/playwright
        if os.path.isdir(playwright_path):
            candidate = os.path.join(playwright_path, 'bin', 'playwright')
            if os.path.isfile(candidate):
                playwright_path = candidate
            else:
                import glob
                patterns = [os.path.join(playwright_path, 'playwright-*', 'bin', 'playwright'), os.path.join(playwright_path, '*', 'bin', 'playwright')]
                for pattern in patterns:
                    matches = sorted(glob.glob(pattern), reverse=True)
                    if matches:
                        playwright_path = matches[0]
                        break
                else:
                    return jsonify({'success': False, 'valid': False, 'error': f'目录 {playwright_path} 下未找到 Playwright 可执行文件', 'error_type': 'playwright_not_in_dir'}), 400

        if not os.path.exists(playwright_path):
            common_paths = ['/usr/local/bin/playwright', '/usr/bin/playwright', '/opt/playwright/bin/playwright', 'C:\\tool\\playwright\\bin\\playwright.exe']
            found_paths = [p for p in common_paths if os.path.exists(p)]
            return jsonify({'success': False, 'valid': False, 'error': f'Playwright 可执行文件不存在：{playwright_path}', 'error_type': 'file_not_found', 'suggestions': found_paths or ['请确认 Playwright 已正确安装', 'Windows 路径：C:\\tool\\playwright\\bin\\playwright.exe', 'Linux 路径：/usr/local/bin/playwright']}), 400

        if os.name != 'nt':
            if not os.access(playwright_path, os.X_OK):
                return jsonify({'success': False, 'valid': False, 'error': f'Playwright 文件没有执行权限：{playwright_path}', 'error_type': 'permission_denied', 'fix_command': f'chmod +x "{playwright_path}"'}), 400

        import subprocess
        try:
            result = subprocess.run([playwright_path, '--version'], capture_output=True, text=True, timeout=30)
            if result.returncode == 0:
                version_line = result.stdout.strip().split('\n')[0]
                return jsonify({'success': True, 'valid': True, 'message': 'Playwright 路径有效', 'version': version_line, 'path': playwright_path})
            return jsonify({'success': False, 'valid': False, 'error': f'Playwright 执行失败：{result.stderr[:200]}', 'error_type': 'execution_error'}), 400
        except subprocess.TimeoutExpired:
            return jsonify({'success': False, 'valid': False, 'error': 'Playwright 执行超时', 'error_type': 'execution_timeout'}), 400
        except Exception as e:
            return jsonify({'success': False, 'valid': False, 'error': f'执行异常：{str(e)}', 'error_type': 'execution_exception'}), 400
    except Exception as e:
        return jsonify({'success': False, 'valid': False, 'error': f'测试过程发生错误：{str(e)}', 'error_type': 'internal_error'}), 500

@config_bp.route('/save/playwright', methods=['POST'])
def save_playwright_config():
    from models import SystemConfig, db
    try:
        data = request.get_json()
        path = data.get('path', '')
        if not path:
            return jsonify({'success': False, 'error': '路径不能为空'}), 400
        existing = SystemConfig.query.filter_by(config_key='playwright_path').first()
        if existing:
            existing.config_value = path
            existing.updated_at = datetime.now()
        else:
            db.session.add(SystemConfig(config_key='playwright_path', config_value=path, category='playwright'))
        db.session.commit()
        return jsonify({'success': True, 'message': 'Playwright 路径已保存'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500

@config_bp.route('/test/pyunit', methods=['POST'])
def test_pyunit_path():
    try:
        data = request.get_json()
        pyunit_path = data.get('pyunit_path', get_config_value('PYUNIT_PATH', '/usr/bin/pyunit'))

        if not pyunit_path:
            return jsonify({'success': False, 'valid': False, 'error': 'Pyunit 路径不能为空', 'error_type': 'missing_path'}), 400

        if not os.path.exists(pyunit_path):
            if sys.platform == 'win32' and not pyunit_path.lower().endswith('.exe'):
                exe_path = pyunit_path + '.exe'
                if os.path.exists(exe_path):
                    pyunit_path = exe_path
        if not os.path.exists(pyunit_path):
            common_paths = ['/usr/bin/pyunit', '/usr/local/bin/pyunit', '/opt/pyunit/bin/pyunit']
            found_paths = [p for p in common_paths if os.path.exists(p)]
            return jsonify({'success': False, 'valid': False, 'error': f'Pyunit 可执行文件不存在：{pyunit_path}', 'error_type': 'file_not_found', 'suggestions': found_paths or ['请确认 Pyunit 已正确安装', 'Linux 安装：apt-get install pyunit', '容器内已预装：/usr/bin/pyunit']}), 400

        if os.name != 'nt':
            if not os.access(pyunit_path, os.X_OK):
                return jsonify({'success': False, 'valid': False, 'error': f'Pyunit 文件没有执行权限：{pyunit_path}', 'error_type': 'permission_denied', 'fix_command': f'chmod +x "{pyunit_path}"'}), 400

        import subprocess
        try:
            result = subprocess.run([pyunit_path, '--version'], capture_output=True, text=True, timeout=30)
            if result.returncode == 0:
                version_line = result.stdout.strip().split('\n')[0]
                return jsonify({'success': True, 'valid': True, 'message': 'Pyunit 路径有效', 'version': version_line, 'path': pyunit_path})
            return jsonify({'success': False, 'valid': False, 'error': f'Pyunit 执行失败：{result.stderr[:200]}', 'error_type': 'execution_error'}), 400
        except subprocess.TimeoutExpired:
            return jsonify({'success': False, 'valid': False, 'error': 'Pyunit 执行超时', 'error_type': 'execution_timeout'}), 400
        except Exception as e:
            return jsonify({'success': False, 'valid': False, 'error': f'执行异常：{str(e)}', 'error_type': 'execution_exception'}), 400
    except Exception as e:
        return jsonify({'success': False, 'valid': False, 'error': f'测试过程发生错误：{str(e)}', 'error_type': 'internal_error'}), 500

@config_bp.route('/save/pyunit', methods=['POST'])
def save_pyunit_config():
    from models import SystemConfig, db
    try:
        data = request.get_json()
        path = data.get('path', '')
        if not path:
            return jsonify({'success': False, 'error': '路径不能为空'}), 400
        existing = SystemConfig.query.filter_by(config_key='pyunit_path').first()
        if existing:
            existing.config_value = path
            existing.updated_at = datetime.now()
        else:
            db.session.add(SystemConfig(config_key='pyunit_path', config_value=path, category='pyunit'))
        db.session.commit()
        return jsonify({'success': True, 'message': 'Pyunit 路径已保存'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500

@config_bp.route('/export', methods=['GET'])
def export_config():
    try:
        from models import SystemConfig, db
        all_configs = {}
        for cfg in SystemConfig.query.all():
            all_configs[cfg.config_key] = cfg.config_value
        stored_db_config = load_db_config() or {}

        config_data = {
            'openai': {
                'api_key': all_configs.get('openai_api_key', ''),
                'base_url': all_configs.get('openai_base_url', 'https://dashscope.aliyuncs.com/compatible-mode/v1'),
                'model': all_configs.get('openai_model', 'deepseek-v4-pro'),
                'timeout': int(all_configs.get('openai_timeout', '120')),
                'model_type': all_configs.get('openai_model_type', 'openai_compatible')
            },
            'playwright': {'path': all_configs.get('playwright_path', '/usr/local/bin/playwright')},
            'pyunit': {'path': all_configs.get('pyunit_path', '/usr/bin/pyunit')},
            'database': {
                'conn_type': stored_db_config.get('conn_type', 'host'),
                'host': stored_db_config.get('host', 'localhost'),
                'port': stored_db_config.get('port', '3306'),
                'database': stored_db_config.get('database', 'playwright_ai_platform'),
                'username': stored_db_config.get('username', 'root'),
                'password': stored_db_config.get('password', '')
            },
            'system': {'version': '1.0.0', 'export_time': datetime.now().isoformat()}
        }
        return jsonify({'success': True, 'config': config_data})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@config_bp.route('/import', methods=['POST'])
def import_config():
    try:
        data = request.get_json()
        config_data = data.get('config')
        if not config_data:
            return jsonify({'success': False, 'error': '配置数据不能为空'}), 400
        if 'openai' not in config_data or 'playwright' not in config_data:
            return jsonify({'success': False, 'error': '配置格式错误：缺少 openai 或 playwright 配置项'}), 400

        from models import SystemConfig, db
        for key in ['openai_api_key', 'openai_base_url', 'openai_model', 'openai_timeout', 'openai_model_type']:
            value = config_data['openai'].get(key.replace('openai_', '')) or config_data['openai'].get(key, '')
            if key == 'openai_api_key' and value == '***masked***':
                continue
            existing = SystemConfig.query.filter_by(config_key=key).first()
            if existing:
                existing.config_value = value
                existing.updated_at = datetime.now()
            else:
                db.session.add(SystemConfig(config_key=key, config_value=value, category='openai'))

        playwright_path = config_data['playwright'].get('path', '')
        if playwright_path:
            existing = SystemConfig.query.filter_by(config_key='playwright_path').first()
            if existing:
                existing.config_value = playwright_path
                existing.updated_at = datetime.now()
            else:
                db.session.add(SystemConfig(config_key='playwright_path', config_value=playwright_path, category='playwright'))

        if 'pyunit' in config_data:
            pyunit_path = config_data['pyunit'].get('path', '')
            if pyunit_path:
                existing = SystemConfig.query.filter_by(config_key='pyunit_path').first()
                if existing:
                    existing.config_value = pyunit_path
                    existing.updated_at = datetime.now()
                else:
                    db.session.add(SystemConfig(config_key='pyunit_path', config_value=pyunit_path, category='pyunit'))

        if 'database' in config_data:
            db_conf = config_data['database']
            save_db_config({
                'conn_type': db_conf.get('conn_type', 'host'),
                'url': db_conf.get('url', ''),
                'host': db_conf.get('host', ''),
                'port': db_conf.get('port', '3306'),
                'database': db_conf.get('database', ''),
                'username': db_conf.get('username', 'root'),
                'password': db_conf.get('password', ''),
                'saved_at': datetime.now().isoformat()
            })

        db.session.commit()
        return jsonify({'success': True, 'message': '配置导入成功（已写入数据库）', 'config': config_data})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500

@config_bp.route('/db/test', methods=['POST'])
def test_database_connection():
    try:
        data = request.get_json()
        conn_type = data.get('conn_type', 'host')
        save_password = data.get('save_password', False)

        if conn_type == 'url':
            db_url = data.get('url', '').strip()
            if not db_url:
                return jsonify({'success': False, 'connected': False, 'error': '数据库 URL 不能为空', 'error_type': 'missing_url'}), 400
            if not db_url.startswith(('jdbc:mysql://', 'mysql://', 'mysql+pymysql://')):
                if '://' in db_url and not db_url.startswith('jdbc:'):
                    db_url = 'jdbc:mysql://' + db_url
                elif '://' not in db_url:
                    return jsonify({'success': False, 'connected': False, 'error': 'URL 格式无效', 'error_type': 'invalid_url_format'}), 400
            import re
            url_clean = db_url.replace('jdbc:mysql://', '').replace('mysql+pymysql://', '').replace('mysql://', '')
            match = re.match(r'([^:/]+):(\d+)/([^?]+)', url_clean)
            if match:
                display_host = match.group(1)
                display_port = match.group(2)
                display_db = match.group(3).split('?')[0]
            else:
                display_host = url_clean.split('/')[0] if '/' in url_clean else url_clean
                display_port = '3306'
                display_db = ''
            sqlalchemy_url = db_url.replace('jdbc:mysql://', 'mysql+pymysql://')
            if sqlalchemy_url.startswith('mysql://'):
                sqlalchemy_url = sqlalchemy_url.replace('mysql://', 'mysql+pymysql://')
            import os
            docker_mysql_host = os.environ.get('MYSQL_HOST') or os.environ.get('DB_HOST') or 'mysql'
            if os.path.exists('/.dockerenv'):
                for local_alias in ('localhost', '127.0.0.1', 'host.docker.internal'):
                    sqlalchemy_url = sqlalchemy_url.replace(f'//{local_alias}:', f'//{docker_mysql_host}:')
        else:
            host = str(data.get('host', '')).strip()
            port = str(data.get('port', 3306)).strip()
            database = str(data.get('database', '')).strip()
            username = str(data.get('username', 'root')).strip()
            original_host = host
            import os
            docker_mysql_host = os.environ.get('MYSQL_HOST') or os.environ.get('DB_HOST') or 'mysql'
            if os.path.exists('/.dockerenv') and host in ('localhost', '127.0.0.1', 'host.docker.internal'):
                host = docker_mysql_host
            password = data.get('password', '')
            if not host:
                return jsonify({'success': False, 'connected': False, 'error': '主机地址不能为空', 'error_type': 'missing_host'}), 400
            if not database:
                return jsonify({'success': False, 'connected': False, 'error': '数据库名称不能为空', 'error_type': 'missing_database'}), 400
            display_host = original_host
            display_port = port
            display_db = database
            db_url = f'jdbc:mysql://{host}:{port}/{database}'
            sqlalchemy_url = f'mysql+pymysql://{username}:{password}@{host}:{port}/{database}?charset=utf8mb4'

        try:
            import pymysql
            from urllib.parse import urlparse
            parsed = urlparse(sqlalchemy_url)
            db_hostname = parsed.hostname or display_host
            db_portnum = parsed.port or (int(display_port) if display_port.isdigit() else 3306)
            db_username = parsed.username or (data.get('username', 'root'))
            db_password = parsed.password or (data.get('password', ''))
            db_dbname = parsed.path.lstrip('/') or display_db

            start_time = datetime.now()
            connection = pymysql.connect(host=db_hostname, port=db_portnum, user=db_username, password=db_password, database=db_dbname, charset='utf8mb4', connect_timeout=10, read_timeout=5)
            response_time = (datetime.now() - start_time).total_seconds()

            with connection.cursor() as cursor:
                cursor.execute('SELECT VERSION()')
                version_info = cursor.fetchone()
                mysql_version = version_info[0] if version_info else 'Unknown'
                cursor.execute('SHOW DATABASES')
                databases = [row[0] for row in cursor.fetchall()]
                try:
                    cursor.execute(f'USE `{db_dbname}`')
                    cursor.execute('SHOW TABLES')
                    tables = [row[0] for row in cursor.fetchall()]
                except Exception:
                    tables = []
            connection.close()

            result = {'success': True, 'connected': True, 'message': '数据库连接成功', 'conn_type': conn_type, 'connection_info': {'host': display_host, 'port': display_port, 'database': display_db, 'username': db_username, 'url': db_url}, 'server_info': {'version': mysql_version, 'databases': databases, 'tables': tables, 'table_count': len(tables)}, 'response_time': round(response_time, 3)}

            if save_password:
                config_to_save = {'conn_type': conn_type, 'url': db_url if conn_type == 'url' else '', 'host': display_host if conn_type == 'host' else '', 'port': display_port, 'database': display_db, 'username': db_username, 'password': db_password, 'sqlalchemy_url': sqlalchemy_url, 'saved_at': datetime.now().isoformat(), 'last_test_success': True, 'last_test_time': datetime.now().isoformat()}
                save_db_config(config_to_save)
                result['saved'] = True
            else:
                result['saved'] = False
            return jsonify(result)
        except ImportError:
            return jsonify({'success': False, 'connected': False, 'error': '缺少 pymysql 库', 'error_type': 'missing_dependency'}), 500
        except pymysql.err.OperationalError as e:
            error_code, error_msg = e.args[0], str(e.args[1]) if len(e.args) > 1 else str(e)
            if error_code == 1045:
                error_msg = '认证失败：用户名或密码错误'
                error_type = 'auth_error'
            elif error_code == 2003:
                error_msg = f'无法连接到数据库服务器 {display_host}:{display_port}'
                error_type = 'refused'
            elif error_code == 2005:
                error_msg = '未知的主机名称'
                error_type = 'unknown_host'
            elif error_code == 1049:
                error_msg = f'数据库 "{display_db}" 不存在'
                error_type = 'database_not_found'
            elif error_code == 1129:
                error_msg = 'IP 地址被暂时封锁'
                error_type = 'blocked'
            else:
                error_msg = f'数据库操作错误 ({error_code}): {error_msg}'
            return jsonify({'success': False, 'connected': False, 'error': error_msg, 'error_type': error_type, 'error_code': error_code}), 400
        except Exception as e:
            return jsonify({'success': False, 'connected': False, 'error': f'数据库连接异常：{str(e)}', 'error_type': 'exception'}), 400
    except Exception as e:
        return jsonify({'success': False, 'connected': False, 'error': f'测试过程发生内部错误：{str(e)}', 'error_type': 'internal_error'}), 500

@config_bp.route('/db/save', methods=['POST'])
def save_database_config():
    try:
        data = request.get_json()
        config_to_save = {'conn_type': data.get('conn_type', 'host'), 'url': data.get('url', ''), 'host': data.get('host', ''), 'port': data.get('port', '3306'), 'database': data.get('database', ''), 'username': data.get('username', 'root'), 'password': data.get('password', ''), 'sqlalchemy_url': data.get('sqlalchemy_url', ''), 'saved_at': datetime.now().isoformat()}

        save_db_config(config_to_save)
        from models import SystemConfig, db
        openai = data.get('openai', {})
        for key, cfg_key in [('api_key', 'openai_api_key'), ('base_url', 'openai_base_url'), ('model', 'openai_model'), ('timeout', 'openai_timeout'), ('model_type', 'openai_model_type')]:
            val = openai.get(key, '')
            if key == 'api_key' and val == '***masked***':
                continue
            if val or cfg_key == 'openai_model':
                existing = SystemConfig.query.filter_by(config_key=cfg_key).first()
                if existing:
                    existing.config_value = val
                    existing.updated_at = datetime.now()
                else:
                    db.session.add(SystemConfig(config_key=cfg_key, config_value=val, category='openai'))
        playwright = data.get('playwright', {})
        playwright_path = playwright.get('path', '')
        if playwright_path:
            existing = SystemConfig.query.filter_by(config_key='playwright_path').first()
            if existing:
                existing.config_value = playwright_path
                existing.updated_at = datetime.now()
            else:
                db.session.add(SystemConfig(config_key='playwright_path', config_value=playwright_path, category='playwright'))
        pyunit = data.get('pyunit', {})
        pyunit_path = pyunit.get('path', '')
        if pyunit_path:
            existing = SystemConfig.query.filter_by(config_key='pyunit_path').first()
            if existing:
                existing.config_value = pyunit_path
                existing.updated_at = datetime.now()
            else:
                db.session.add(SystemConfig(config_key='pyunit_path', config_value=pyunit_path, category='pyunit'))
        db.session.commit()

        response_config = config_to_save.copy()
        if response_config.get('password'):
            response_config['password_masked'] = '*' * len(response_config['password'])
            del response_config['password']
        return jsonify({'success': True, 'message': '数据库配置已保存', 'config': response_config})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@config_bp.route('/db/config', methods=['GET'])
def get_database_config():
    try:
        config = load_db_config()
        if config:
            response = config.copy()
            if 'password' in response and response['password']:
                response['has_password'] = True
                response['password_masked'] = '*' * min(len(response['password']), 12)
                del response['password']
            from models import SystemConfig
            sys_cfgs = {cfg.config_key: cfg.config_value for cfg in SystemConfig.query.all()}
            response['openai'] = {
                'api_key': '' if sys_cfgs.get('openai_api_key', '') == '***masked***' else sys_cfgs.get('openai_api_key', ''),
                'base_url': sys_cfgs.get('openai_base_url', ''),
                'model': sys_cfgs.get('openai_model', ''),
                'timeout': sys_cfgs.get('openai_timeout', '120'),
                'model_type': sys_cfgs.get('openai_model_type', 'openai_compatible'),
            }
            response['playwright'] = {'path': sys_cfgs.get('playwright_path', '')}
            response['pyunit'] = {'path': sys_cfgs.get('pyunit_path', '')}
            return jsonify({'success': True, 'config': response})
        return jsonify({'success': True, 'config': None, 'message': '暂无已保存的数据库配置'})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@config_bp.route('/db/databases', methods=['POST'])
def list_databases():
    try:
        data = request.get_json()
        conn_type = data.get('conn_type', 'host')
        if conn_type == 'url':
            db_url = data.get('url', '')
            import re
            url_clean = db_url.replace('jdbc:mysql://', '').replace('mysql+pymysql://', '').replace('mysql://', '')
            match = re.match(r'([^:/]+):(\d+)', url_clean)
            host = match.group(1) if match else ''
            port = int(match.group(2)) if match else 3306
            username = data.get('username', 'root')
            password = data.get('password', '')
        else:
            host = data.get('host', '')
            port = int(data.get('port', 3306))
            username = data.get('username', 'root')
            password = data.get('password', '')

        import pymysql
        connection = pymysql.connect(host=host, port=port, user=username, password=password, charset='utf8mb4', connect_timeout=10)
        with connection.cursor() as cursor:
            cursor.execute('SHOW DATABASES')
            dbs = [row[0] for row in cursor.fetchall()]
        connection.close()
        return jsonify({'success': True, 'databases': dbs})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 400