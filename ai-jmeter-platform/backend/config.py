import os
from dotenv import load_dotenv

# 加载根目录的 .env 文件（本地开发用，Docker 下由 docker-compose 注入）
env_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), '.env')
load_dotenv(env_path)

# Docker 目录结构可能不同，再尝试上一级
root_env = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '.env')
if os.path.exists(root_env):
    load_dotenv(root_env, override=False)

class Config:
    # Flask 安全密钥
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'jmeter-ai-platform-secret-key-2026'
    DEBUG = os.environ.get('DEBUG', 'False').lower() == 'true'
    
    # AI 配置
    OPENAI_API_KEY = os.environ.get('OPENAI_API_KEY') or ''
    OPENAI_BASE_URL = os.environ.get('OPENAI_BASE_URL') or ''
    OPENAI_MODEL = os.environ.get('MODEL') or ''
    
    # JMeter 配置
    JMETER_PATH = os.environ.get('JMETER_PATH') or '/usr/local/jmeter/bin/jmeter'
    JMETER_VERSION = os.environ.get('JMETER_VERSION') or '5.6.3'
    
    # 数据库配置 (SQLAlchemy)
    DB_HOST = os.environ.get('DB_HOST') or 'localhost'
    DB_PORT = os.environ.get('DB_PORT') or '3306'
    DB_NAME = os.environ.get('DB_NAME') or 'jmeter_ai_platform'
    DB_USER = os.environ.get('DB_USER') or 'root'
    DB_PASSWORD = os.environ.get('DB_PASSWORD') or ''
    
    # SQLAlchemy 数据库 URL
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL') or \
        f'mysql+pymysql://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}?charset=utf8mb4'
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENCODING = 'utf8mb4'
    SQLALCHEMY_ECHO = DEBUG  # 调试模式时打印 SQL
    
    # 存储路径配置
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
    STORAGE_DIR = os.environ.get('STORAGE_DIR') or os.path.join(BASE_DIR, '..', 'storage')
    SCRIPT_DIR = os.environ.get('SCRIPTS_DIR') or os.path.join(STORAGE_DIR, 'scripts')
    REPORT_DIR = os.environ.get('REPORTS_DIR') or os.path.join(STORAGE_DIR, 'reports')
    DATA_DIR = os.environ.get('DATA_DIR') or os.path.join(STORAGE_DIR, 'data')
    LOG_DIR = os.environ.get('LOGS_DIR') or os.path.join(STORAGE_DIR, 'logs')
    NMAP_REPORT_DIR = os.environ.get('NMAP_REPORT_DIR') or os.path.join(STORAGE_DIR, 'nmap_reports')
    NMAP_API_DIR = os.environ.get('NMAP_API_DIR') or os.path.join(STORAGE_DIR, 'nmap_api_reports')
    
    @staticmethod
    def get_jmeter_path():
        """优先读数据库 system_configs.jmeter_path，没有则用 env 默认值"""
        try:
            from models import SystemConfig
            from flask import current_app
            with current_app.app_context():
                cfg = SystemConfig.query.filter_by(config_key='jmeter_path').first()
                if cfg and cfg.config_value and os.path.exists(cfg.config_value):
                    return cfg.config_value
        except Exception:
            pass
        return os.environ.get('JMETER_PATH') or '/usr/local/jmeter/bin/jmeter'

    @staticmethod
    def get_nmap_path():
        """优先读数据库 system_configs.nmap_path，没有则用 env 默认值"""
        try:
            from models import SystemConfig
            from flask import current_app
            with current_app.app_context():
                cfg = SystemConfig.query.filter_by(config_key='nmap_path').first()
                if cfg and cfg.config_value:
                    return cfg.config_value
        except Exception:
            pass
        return os.environ.get('NMAP_PATH') or 'nmap'

    @staticmethod
    def init_app(app):
        """初始化应用配置"""
        # 创建必要的目录
        for directory in [Config.STORAGE_DIR, Config.SCRIPT_DIR, Config.REPORT_DIR, Config.DATA_DIR, Config.LOG_DIR, Config.NMAP_REPORT_DIR, Config.NMAP_API_DIR]:
            os.makedirs(directory, exist_ok=True)
        
        # 打印配置信息（调试模式）
        if Config.DEBUG:
            print(f"[DEBUG] Database URI: {Config.SQLALCHEMY_DATABASE_URI}")
            print(f"[DEBUG] JMeter Path: {Config.JMETER_PATH}")
            print(f"[DEBUG] Storage Dir: {Config.STORAGE_DIR}")
