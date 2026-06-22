from flask import Blueprint, request, jsonify
import os
import sys
import requests
from datetime import datetime

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# 避免循环导入，直接从环境变量读取配置
def get_config_value(key, default_value):
    """从环境变量或配置文件获取配置值"""
    return os.environ.get(key, default_value)

# 数据库配置存储路径
DB_CONFIG_FILE = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    'storage', 'db_config.json'
)

def load_db_config():
    """加载已保存的数据库配置"""
    try:
        if os.path.exists(DB_CONFIG_FILE):
            with open(DB_CONFIG_FILE, 'r', encoding='utf-8') as f:
                import json
                config = json.load(f)
                # 安全处理：隐藏密码
                if 'password' in config and config['password']:
                    config['password_masked'] = '*' * len(config['password'])
                return config
    except Exception as e:
        print(f'[WARN] 加载数据库配置失败: {e}')
    return None

def save_db_config(config):
    """保存数据库配置到本地文件"""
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
        api_key = data.get('api_key', '')
        base_url = data.get('base_url', '')
        model = data.get('model', '')
        model_type = data.get('model_type', 'openai_compatible')

        if not api_key or api_key == '***masked***' and model_type != 'ollama':
            return jsonify({
                'success': False,
                'connected': False,
                'error': 'API Key 不能为空',
                'error_type': 'missing_api_key'
            }), 400

        providers = {
            'openai_compatible': 'OpenAI 兼容',
            'dashscope': 'DashScope',
            'ollama': 'Ollama',
            'qianfan': '千帆',
            'zhipu': '智谱',
        }
        provider_name = providers.get(model_type, 'OpenAI 兼容')

        provider_classes = {
            'openai_compatible': AIService.__subclasses__()[0].__class__.__mro__[0] if AIService.__subclasses__() else None,
        }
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
    """保存 AI 配置到数据库"""
    try:
        data = request.get_json()
        api_key = data.get('api_key', '')
        base_url = data.get('base_url', '')
        model = data.get('model', '')
        timeout = data.get('timeout', 120)
        model_type = data.get('model_type', 'openai_compatible')

        if not api_key or api_key == '***masked***' and model_type != 'ollama':
            return jsonify({'success': False, 'error': 'API Key 不能为空'}), 400

        from models import SystemConfig, db

        config_items = {
            'openai_api_key': api_key,
            'openai_base_url': base_url,
            'openai_model': model,
            'openai_timeout': str(timeout),
            'openai_model_type': model_type,
        }

        for key, value in config_items.items():
            existing = SystemConfig.query.filter_by(config_key=key).first()
            if existing:
                existing.config_value = value
                existing.updated_at = datetime.now()
            else:
                new_config = SystemConfig(
                    config_key=key,
                    config_value=value,
                    category='openai'
                )
                db.session.add(new_config)

        db.session.commit()

        masked_key = api_key[:4] + '****' + api_key[-4:] if len(api_key) > 8 else '****'
        return jsonify({
            'success': True,
            'message': 'OpenAI 配置已保存',
            'config': {
                'api_key': masked_key,
                'base_url': base_url,
                'model': model,
                'timeout': timeout
            }
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': f'保存失败：{str(e)}'}), 500


@config_bp.route('/test/jmeter', methods=['POST'])
def test_jmeter_path():
    """测试 JMeter 路径"""
    try:
        data = request.get_json()
        jmeter_path = data.get('jmeter_path', get_config_value('JMETER_PATH', '/usr/bin/jmeter'))

        if not jmeter_path:
            return jsonify({
                'success': False,
                'valid': False,
                'error': 'JMeter 路径不能为空',
                'error_type': 'missing_path'
            }), 400

        # 智能路径解析：如果用户填的是目录（JMETER_HOME），自动拼接 bin/jmeter
        if os.path.isdir(jmeter_path):
            # 尝试直接拼接
            candidate = os.path.join(jmeter_path, 'bin', 'jmeter')
            if os.path.isfile(candidate):
                jmeter_path = candidate
            else:
                # 尝试查找 apache-jmeter-* 子目录
                import glob
                patterns = [
                    os.path.join(jmeter_path, 'apache-jmeter-*', 'bin', 'jmeter'),
                    os.path.join(jmeter_path, '*', 'bin', 'jmeter'),
                ]
                found = False
                for pattern in patterns:
                    matches = sorted(glob.glob(pattern), reverse=True)  # 取最新版本
                    if matches:
                        jmeter_path = matches[0]
                        found = True
                        break
                if not found:
                    return jsonify({
                        'success': False,
                        'valid': False,
                        'error': f'目录 {jmeter_path} 下未找到 JMeter 可执行文件',
                        'error_type': 'jmeter_not_in_dir'
                    }), 400

        # 检查文件是否存在
        if not os.path.exists(jmeter_path):
            # 尝试查找常见路径
            common_paths = [
                '/opt/jmeter/bin/jmeter',
                '/usr/local/jmeter/apache-jmeter-5.6.3/bin/jmeter',
                '/usr/local/jmeter/bin/jmeter',
                '/usr/share/jmeter/bin/jmeter',
                os.path.expanduser('~/jmeter/bin/jmeter'),
                'C:\\tool\\apache-jmeter-5.6\\apache-jmeter-5.6\\bin\\jmeter.bat',
                'C:\\Program Files\\Apache Software Foundation\\JMeter\\bin\\jmeter.bat',
            ]

            found_paths = [p for p in common_paths if os.path.exists(p)]

            return jsonify({
                'success': False,
                'valid': False,
                'error': f'JMeter 可执行文件不存在：{jmeter_path}',
                'error_type': 'file_not_found',
                'suggestions': found_paths if found_paths else [
                    '请确认 JMeter 已正确安装',
                    'Windows 默认路径：C:\\tool\\apache-jmeter-5.6\\bin\\jmeter.bat',
                    'Linux 默认路径：/opt/jmeter/bin/jmeter',
                    '您可以通过以下命令安装：wget https://dlcdn.apache.org//jmeter/binaries/apache-jmeter-5.6.3.tgz'
                ]
            }), 400

        # 检查文件是否可执行（Linux）
        if os.name != 'nt':  # 非 Windows
            if not os.access(jmeter_path, os.X_OK):
                return jsonify({
                    'success': False,
                    'valid': False,
                    'error': f'JMeter 文件没有执行权限：{jmeter_path}',
                    'error_type': 'permission_denied',
                    'fix_command': f'chmod +x "{jmeter_path}"'
                }), 400

        # 尝试执行 JMeter 获取版本
        import subprocess
        try:
            result = subprocess.run(
                [jmeter_path, '--version'],
                capture_output=True,
                text=True,
                timeout=30
            )

            if result.returncode == 0:
                version_line = result.stdout.strip().split('\n')[0]
                return jsonify({
                    'success': True,
                    'valid': True,
                    'message': 'JMeter 路径有效',
                    'version': version_line,
                    'path': jmeter_path
                })
            else:
                return jsonify({
                    'success': False,
                    'valid': False,
                    'error': f'JMeter 执行失败：{result.stderr[:200]}',
                    'error_type': 'execution_error',
                    'stderr': result.stderr[:500]
                }), 400

        except subprocess.TimeoutExpired:
            return jsonify({
                'success': False,
                'valid': False,
                'error': 'JMeter 执行超时，请检查系统资源',
                'error_type': 'execution_timeout'
            }), 400
        except Exception as e:
            return jsonify({
                'success': False,
                'valid': False,
                'error': f'执行异常：{str(e)}',
                'error_type': 'execution_exception'
            }), 400

    except Exception as e:
        return jsonify({
            'success': False,
            'valid': False,
            'error': f'测试过程发生错误：{str(e)}',
            'error_type': 'internal_error'
        }), 500


@config_bp.route('/save/jmeter', methods=['POST'])
def save_jmeter_config():
    """保存 JMeter 路径到 SystemConfig 表"""
    from models import SystemConfig, db
    try:
        data = request.get_json()
        path = data.get('path', '')

        if not path:
            return jsonify({'success': False, 'error': '路径不能为空'}), 400

        existing = SystemConfig.query.filter_by(config_key='jmeter_path').first()
        if existing:
            existing.config_value = path
            existing.updated_at = datetime.now()
        else:
            db.session.add(SystemConfig(config_key='jmeter_path', config_value=path, category='jmeter'))

        db.session.commit()
        return jsonify({'success': True, 'message': 'JMeter 路径已保存'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500


@config_bp.route('/test/nmap', methods=['POST'])
def test_nmap_path():
    """测试 Nmap 路径"""
    try:
        data = request.get_json()
        nmap_path = data.get('nmap_path', get_config_value('NMAP_PATH', '/usr/bin/nmap'))

        if not nmap_path:
            return jsonify({
                'success': False,
                'valid': False,
                'error': 'Nmap 路径不能为空',
                'error_type': 'missing_path'
            }), 400

        if not os.path.exists(nmap_path):
            if sys.platform == 'win32' and not nmap_path.lower().endswith('.exe'):
                exe_path = nmap_path + '.exe'
                if os.path.exists(exe_path):
                    nmap_path = exe_path
        if not os.path.exists(nmap_path):
            common_paths = [
                '/usr/bin/nmap',
                '/usr/local/bin/nmap',
                '/opt/nmap/bin/nmap',
            ]
            found_paths = [p for p in common_paths if os.path.exists(p)]
            return jsonify({
                'success': False,
                'valid': False,
                'error': f'Nmap 可执行文件不存在：{nmap_path}',
                'error_type': 'file_not_found',
                'suggestions': found_paths or [
                    '请确认 Nmap 已正确安装',
                    'Linux 安装：apt-get install nmap',
                    '容器内已预装：/usr/bin/nmap'
                ]
            }), 400

        if os.name != 'nt':
            if not os.access(nmap_path, os.X_OK):
                return jsonify({
                    'success': False,
                    'valid': False,
                    'error': f'Nmap 文件没有执行权限：{nmap_path}',
                    'error_type': 'permission_denied',
                    'fix_command': f'chmod +x "{nmap_path}"'
                }), 400

        import subprocess
        try:
            result = subprocess.run(
                [nmap_path, '--version'],
                capture_output=True,
                text=True,
                timeout=30
            )

            if result.returncode == 0:
                version_line = result.stdout.strip().split('\n')[0]
                return jsonify({
                    'success': True,
                    'valid': True,
                    'message': 'Nmap 路径有效',
                    'version': version_line,
                    'path': nmap_path
                })
            else:
                return jsonify({
                    'success': False,
                    'valid': False,
                    'error': f'Nmap 执行失败：{result.stderr[:200]}',
                    'error_type': 'execution_error',
                    'stderr': result.stderr[:500]
                }), 400

        except subprocess.TimeoutExpired:
            return jsonify({
                'success': False,
                'valid': False,
                'error': 'Nmap 执行超时',
                'error_type': 'execution_timeout'
            }), 400
        except Exception as e:
            return jsonify({
                'success': False,
                'valid': False,
                'error': f'执行异常：{str(e)}',
                'error_type': 'execution_exception'
            }), 400

    except Exception as e:
        return jsonify({
            'success': False,
            'valid': False,
            'error': f'测试过程发生错误：{str(e)}',
            'error_type': 'internal_error'
        }), 500


@config_bp.route('/save/nmap', methods=['POST'])
def save_nmap_config():
    """保存 Nmap 路径到 SystemConfig 表"""
    from models import SystemConfig, db
    try:
        data = request.get_json()
        path = data.get('path', '')

        if not path:
            return jsonify({'success': False, 'error': '路径不能为空'}), 400

        existing = SystemConfig.query.filter_by(config_key='nmap_path').first()
        if existing:
            existing.config_value = path
            existing.updated_at = datetime.now()
        else:
            db.session.add(SystemConfig(config_key='nmap_path', config_value=path, category='nmap'))

        db.session.commit()
        return jsonify({'success': True, 'message': 'Nmap 路径已保存'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500


@config_bp.route('/export', methods=['GET'])
def export_config():
    """导出配置为 JSON"""
    try:
        from models import SystemConfig, db
        
        # 从数据库读取所有配置
        all_configs = {}
        for cfg in SystemConfig.query.all():
            all_configs[cfg.config_key] = cfg.config_value
        
        # 补充：数据库配置从 db_config.json 读取（密码存在这里）
        stored_db_config = load_db_config() or {}
        
        config_data = {
            'openai': {
                'api_key': '***masked***',
                'base_url': all_configs.get('openai_base_url', 'https://dashscope.aliyuncs.com/compatible-mode/v1'),
                'model': all_configs.get('openai_model', 'deepseek-v4-pro'),
                'timeout': int(all_configs.get('openai_timeout', '120')),
                'model_type': all_configs.get('openai_model_type', 'openai_compatible')
            },
            'jmeter': {
                'path': all_configs.get('jmeter_path', 'C:\\tool\\apache-jmeter-5.6\\apache-jmeter-5.6\\bin\\jmeter.bat')
            },
            'nmap': {
                'path': all_configs.get('nmap_path', '/usr/bin/nmap')
            },
            'database': {
                'conn_type': stored_db_config.get('conn_type', 'host'),
                'host': stored_db_config.get('host', 'localhost'),
                'port': stored_db_config.get('port', '3306'),
                'database': stored_db_config.get('database', 'jmeter_ai_platform'),
                'username': stored_db_config.get('username', 'jmeter_ai'),
                'password': stored_db_config.get('password', '')
            },
            'system': {
                'version': '1.0.0',
                'export_time': datetime.now().isoformat()
            }
        }

        return jsonify({
            'success': True,
            'config': config_data
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@config_bp.route('/import', methods=['POST'])
def import_config():
    """从 JSON 导入配置（实际写入 SystemConfig 表和 db_config.json）"""
    try:
        data = request.get_json()
        config_data = data.get('config')

        if not config_data:
            return jsonify({
                'success': False,
                'error': '配置数据不能为空'
            }), 400

        if 'openai' not in config_data or 'jmeter' not in config_data:
            return jsonify({
                'success': False,
                'error': '配置格式错误：缺少 openai 或 jmeter 配置项'
            }), 400

        from models import SystemConfig, db

        # 写入 openai 配置
        for key in ['openai_api_key', 'openai_base_url', 'openai_model', 'openai_timeout', 'openai_model_type']:
            value = config_data['openai'].get(key.replace('openai_', '')) or config_data['openai'].get(key, '')
            existing = SystemConfig.query.filter_by(config_key=key).first()
            if existing:
                existing.config_value = value
                existing.updated_at = datetime.now()
            else:
                db.session.add(SystemConfig(config_key=key, config_value=value, category='openai'))

        # 写入 jmeter 配置
        jmeter_path = config_data['jmeter'].get('path', '')
        if jmeter_path:
            existing = SystemConfig.query.filter_by(config_key='jmeter_path').first()
            if existing:
                existing.config_value = jmeter_path
                existing.updated_at = datetime.now()
            else:
                db.session.add(SystemConfig(config_key='jmeter_path', config_value=jmeter_path, category='jmeter'))

        # 写入 nmap 配置
        if 'nmap' in config_data:
            nmap_path = config_data['nmap'].get('path', '')
            if nmap_path:
                existing = SystemConfig.query.filter_by(config_key='nmap_path').first()
                if existing:
                    existing.config_value = nmap_path
                    existing.updated_at = datetime.now()
                else:
                    db.session.add(SystemConfig(config_key='nmap_path', config_value=nmap_path, category='nmap'))

        # 写入数据库配置到 db_config.json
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
        return jsonify({
            'success': True,
            'message': '配置导入成功（已写入数据库）',
            'config': config_data
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


# ==================== 数据库配置相关 API ====================

@config_bp.route('/db/test', methods=['POST'])
def test_database_connection():
    """测试数据库连接（支持主机连接和URL连接两种方式）"""
    try:
        data = request.get_json()
        conn_type = data.get('conn_type', 'host')  # 'host' 或 'url'
        save_password = data.get('save_password', False)

        if conn_type == 'url':
            # URL 连接方式
            db_url = data.get('url', '').strip()
            if not db_url:
                return jsonify({
                    'success': False,
                    'connected': False,
                    'error': '数据库 URL 不能为空',
                    'error_type': 'missing_url'
                }), 400

            # 验证 URL 格式
            if not db_url.startswith(('jdbc:mysql://', 'mysql://', 'mysql+pymysql://')):
                # 尝试自动补全前缀
                if '://' in db_url and not db_url.startswith('jdbc:'):
                    db_url = 'jdbc:mysql://' + db_url
                elif '://' not in db_url:
                    return jsonify({
                        'success': False,
                        'connected': False,
                        'error': 'URL 格式无效，请使用 jdbc:mysql:// 或 mysql:// 格式',
                        'error_type': 'invalid_url_format'
                }), 400

            # 从 URL 解析连接信息用于显示
            import re
            url_clean = db_url.replace('jdbc:mysql://', '').replace('mysql+pymysql://', '').replace('mysql://', '')
            # 提取 host:port/dbname
            match = re.match(r'([^:/]+):(\d+)/([^?]+)', url_clean)
            if match:
                display_host = match.group(1)
                display_port = match.group(2)
                display_db = match.group(3).split('?')[0]
            else:
                display_host = url_clean.split('/')[0] if '/' in url_clean else url_clean
                display_port = '3306'
                display_db = ''

            # 转换为 SQLAlchemy 可用的 URL（去掉 jdbc: 前缀）
            sqlalchemy_url = db_url.replace('jdbc:mysql://', 'mysql+pymysql://')
            if sqlalchemy_url.startswith('mysql://'):
                sqlalchemy_url = sqlalchemy_url.replace('mysql://', 'mysql+pymysql://')

            # Docker 环境下 URL 中的 localhost 映射
            import os
            docker_mysql_host = os.environ.get('MYSQL_HOST') or os.environ.get('DB_HOST') or 'mysql'
            if os.path.exists('/.dockerenv'):
                for local_alias in ('localhost', '127.0.0.1', 'host.docker.internal'):
                    sqlalchemy_url = sqlalchemy_url.replace(f'//{local_alias}:', f'//{docker_mysql_host}:')

        else:
            # 主机连接方式
            host = str(data.get('host', '')).strip()
            port = str(data.get('port', 3306)).strip()
            database = str(data.get('database', '')).strip()
            username = str(data.get('username', 'root')).strip()

            # Docker 环境下，前端填 localhost/127.0.0.1 需要映射为 MySQL 容器地址
            import os
            docker_mysql_host = os.environ.get('MYSQL_HOST') or os.environ.get('DB_HOST') or 'mysql'
            if os.path.exists('/.dockerenv') and host in ('localhost', '127.0.0.1', 'host.docker.internal'):
                original_host = host
                host = docker_mysql_host
            password = data.get('password', '')

            if not host:
                return jsonify({
                    'success': False,
                    'connected': False,
                    'error': '主机地址不能为空',
                    'error_type': 'missing_host'
                }), 400
            if not database:
                return jsonify({
                    'success': False,
                    'connected': False,
                    'error': '数据库名称不能为空',
                    'error_type': 'missing_database'
                }), 400

            display_host = original_host if 'original_host' in locals() else host
            display_port = port
            display_db = database
            db_url = f'jdbc:mysql://{host}:{port}/{database}'
            sqlalchemy_url = f'mysql+pymysql://{username}:{password}@{host}:{port}/{database}?charset=utf8mb4'

        # 尝试建立数据库连接
        try:
            import pymysql
            from urllib.parse import urlparse, parse_qs

            # 解析 SQLAlchemy URL 获取连接参数
            parsed = urlparse(sqlalchemy_url)
            db_hostname = parsed.hostname or display_host
            db_portnum = parsed.port or (int(display_port) if display_port.isdigit() else 3306)
            db_username = parsed.username or (data.get('username', 'root'))
            db_password = parsed.password or (data.get('password', ''))
            db_dbname = parsed.path.lstrip('/') or display_db

            # 测试连接
            start_time = datetime.now()
            connection = pymysql.connect(
                host=db_hostname,
                port=db_portnum,
                user=db_username,
                password=db_password,
                database=db_dbname,
                charset='utf8mb4',
                connect_timeout=10,
                read_timeout=5
            )
            response_time = (datetime.now() - start_time).total_seconds()

            # 获取服务器信息
            with connection.cursor() as cursor:
                cursor.execute('SELECT VERSION()')
                version_info = cursor.fetchone()
                mysql_version = version_info[0] if version_info else 'Unknown'

                # 获取数据库列表
                cursor.execute('SHOW DATABASES')
                databases = [row[0] for row in cursor.fetchall()]

                # 获取当前数据库的表列表
                try:
                    cursor.execute(f'USE `{db_dbname}`')
                    cursor.execute('SHOW TABLES')
                    tables = [row[0] for row in cursor.fetchall()]
                except Exception:
                    tables = []

            connection.close()

            result = {
                'success': True,
                'connected': True,
                'message': '数据库连接成功',
                'conn_type': conn_type,
                'connection_info': {
                    'host': display_host,
                    'port': display_port,
                    'database': display_db,
                    'username': db_username,
                    'url': db_url
                },
                'server_info': {
                    'version': mysql_version,
                    'databases': databases,
                    'tables': tables,
                    'table_count': len(tables)
                },
                'response_time': round(response_time, 3)
            }

            # 如果用户选择保存密码，则保存配置
            if save_password:
                config_to_save = {
                    'conn_type': conn_type,
                    'url': db_url if conn_type == 'url' else '',
                    'host': display_host if conn_type == 'host' else '',
                    'port': display_port,
                    'database': display_db,
                    'username': db_username,
                    'password': db_password,
                    'sqlalchemy_url': sqlalchemy_url,
                    'saved_at': datetime.now().isoformat(),
                    'last_test_success': True,
                    'last_test_time': datetime.now().isoformat()
                }
                save_db_config(config_to_save)
                result['saved'] = True
            else:
                result['saved'] = False

            return jsonify(result)

        except ImportError:
            return jsonify({
                'success': False,
                'connected': False,
                'error': '缺少 pymysql 库，请执行：pip install pymysql',
                'error_type': 'missing_dependency'
            }), 500
        except pymysql.err.OperationalError as e:
            error_code, error_msg = e.args[0], str(e.args[1]) if len(e.args) > 1 else str(e)
            error_type = 'connection_error'

            # 根据错误码分类
            if error_code == 1045:
                error_msg = '认证失败：用户名或密码错误'
                error_type = 'auth_error'
            elif error_code == 2003:
                error_msg = f'无法连接到数据库服务器 {display_host}:{display_port}，请确认服务是否启动'
                error_type = 'refused'
            elif error_code == 2005:
                error_msg = '未知的主机名称，请检查主机地址是否正确'
                error_type = 'unknown_host'
            elif error_code == 1049:
                error_msg = f'数据库 "{display_db}" 不存在，请先创建该数据库'
                error_type = 'database_not_found'
            elif error_code == 1129:
                error_msg = '因多次连接失败，IP 地址被暂时封锁，请稍后重试或联系管理员解锁'
                error_type = 'blocked'
            else:
                error_msg = f'数据库操作错误 ({error_code}): {error_msg}'

            return jsonify({
                'success': False,
                'connected': False,
                'error': error_msg,
                'error_type': error_type,
                'error_code': error_code
            }), 400
        except Exception as e:
            return jsonify({
                'success': False,
                'connected': False,
                'error': f'数据库连接异常：{str(e)}',
                'error_type': 'exception'
            }), 400

    except Exception as e:
        return jsonify({
            'success': False,
            'connected': False,
            'error': f'测试过程发生内部错误：{str(e)}',
            'error_type': 'internal_error'
        }), 500


@config_bp.route('/db/save', methods=['POST'])
def save_database_config():
    """保存数据库配置"""
    try:
        data = request.get_json()
        config_to_save = {
            'conn_type': data.get('conn_type', 'host'),
            'url': data.get('url', ''),
            'host': data.get('host', ''),
            'port': data.get('port', '3306'),
            'database': data.get('database', ''),
            'username': data.get('username', 'root'),
            'password': data.get('password', ''),
            'sqlalchemy_url': data.get('sqlalchemy_url', ''),
            'saved_at': datetime.now().isoformat()
        }

        if save_db_config(config_to_save):
            # 同时保存 OpenAI / JMeter 配置到 system_configs 表
            from models import SystemConfig, db
            openai = data.get('openai', {})
            for key, cfg_key in [('api_key', 'openai_api_key'), ('base_url', 'openai_base_url'), ('model', 'openai_model'), ('timeout', 'openai_timeout'), ('model_type', 'openai_model_type')]:
                val = openai.get(key, '')
                if val:
                    existing = SystemConfig.query.filter_by(config_key=cfg_key).first()
                    if existing:
                        existing.config_value = val
                        existing.updated_at = datetime.now()
                    else:
                        db.session.add(SystemConfig(config_key=cfg_key, config_value=val, category='openai'))
            jmeter = data.get('jmeter', {})
            jmeter_path = jmeter.get('path', '')
            if jmeter_path:
                existing = SystemConfig.query.filter_by(config_key='jmeter_path').first()
                if existing:
                    existing.config_value = jmeter_path
                    existing.updated_at = datetime.now()
                else:
                    db.session.add(SystemConfig(config_key='jmeter_path', config_value=jmeter_path, category='jmeter'))
            nmap = data.get('nmap', {})
            nmap_path = nmap.get('path', '')
            if nmap_path:
                existing = SystemConfig.query.filter_by(config_key='nmap_path').first()
                if existing:
                    existing.config_value = nmap_path
                    existing.updated_at = datetime.now()
                else:
                    db.session.add(SystemConfig(config_key='nmap_path', config_value=nmap_path, category='nmap'))
            db.session.commit()

            # 返回时隐藏密码
            response_config = config_to_save.copy()
            if response_config['password']:
                response_config['password_masked'] = '*' * len(response_config['password'])
                del response_config['password']

            return jsonify({
                'success': True,
                'message': '数据库配置已保存',
                'config': response_config
            })
        else:
            return jsonify({
                'success': False,
                'error': '保存配置文件失败，请检查存储目录权限'
            }), 500

    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@config_bp.route('/db/config', methods=['GET'])
def get_database_config():
    """获取已保存的数据库配置（含 OpenAI/JMeter/Nmap 配置）"""
    try:
        config = load_db_config()
        if config:
            response = config.copy()
            if 'password' in response and response['password']:
                response['has_password'] = True
                response['password_masked'] = '*' * min(len(response['password']), 12)
                del response['password']
        else:
            response = {}

        # 从 system_configs 表补充 OpenAI / JMeter / Nmap 配置
        try:
            from models import SystemConfig, db
            sys_cfgs = {cfg.config_key: cfg.config_value for cfg in SystemConfig.query.all()}
            response['openai'] = {
                'api_key': sys_cfgs.get('openai_api_key', ''),
                'base_url': sys_cfgs.get('openai_base_url', ''),
                'model': sys_cfgs.get('openai_model', ''),
                'timeout': int(sys_cfgs.get('openai_timeout', '120')),
                'model_type': sys_cfgs.get('openai_model_type', ''),
            }
            response['jmeter'] = {
                'path': sys_cfgs.get('jmeter_path', ''),
            }
            response['nmap'] = {
                'path': sys_cfgs.get('nmap_path', ''),
            }
        except Exception:
            pass

        return jsonify({
            'success': True,
            'config': response if response else None
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@config_bp.route('/db/databases', methods=['POST'])
def list_databases():
    """获取数据库列表（需要先有有效连接）"""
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
        connection = pymysql.connect(
            host=host, port=port, user=username,
            password=password, charset='utf8mb4', connect_timeout=10
        )
        with connection.cursor() as cursor:
            cursor.execute('SHOW DATABASES')
            dbs = [row[0] for row in cursor.fetchall()]
        connection.close()

        return jsonify({'success': True, 'databases': dbs})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 400