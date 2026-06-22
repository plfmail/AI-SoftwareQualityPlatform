import requests
import os
from flask import current_app

class OpenAIService:
    """OpenAI 服务 - 从 system_configs 表读取配置，无则回退到环境变量"""

    def _env_config(self):
        """从环境变量获取默认配置"""
        return {
            'api_key': os.environ.get('OPENAI_API_KEY') or os.environ.get('DASHSCOPE_API_KEY') or '',
            'base_url': os.environ.get('OPENAI_BASE_URL') or 'https://dashscope.aliyuncs.com/compatible-mode/v1',
            'model': os.environ.get('MODEL') or 'deepseek-v4-pro',
            'timeout': int(os.environ.get('OPENAI_TIMEOUT', 120))
        }

    def get_config_from_db(self):
        """从数据库获取最新配置，无则回退到环境变量"""
        try:
            from models import SystemConfig
            from app import app

            with app.app_context():
                api_key_config = SystemConfig.query.filter_by(config_key='openai_api_key').first()
                base_url_config = SystemConfig.query.filter_by(config_key='openai_base_url').first()
                model_config = SystemConfig.query.filter_by(config_key='openai_model').first()
                timeout_config = SystemConfig.query.filter_by(config_key='openai_timeout').first()

            env = self._env_config()
            timeout_val = int(timeout_config.config_value) if timeout_config and timeout_config.config_value else env['timeout']
            return {
                'api_key': (api_key_config.config_value if api_key_config and api_key_config.config_value else env['api_key']),
                'base_url': (base_url_config.config_value if base_url_config and base_url_config.config_value else env['base_url']),
                'model': (model_config.config_value if model_config and model_config.config_value else env['model']),
                'timeout': timeout_val
            }
        except Exception as e:
            print(f"[ERROR] Failed to read config from database: {e}")
            return self._env_config()

    def _is_compat_mode(self, base_url):
        return '/chat/completions' in base_url

    def _build_data(self, model, messages, temperature, base_url):
        if self._is_compat_mode(base_url):
            return {
                'model': model,
                'messages': messages,
                'temperature': temperature
            }
        return {
            'model': model,
            'input': {'messages': messages},
            'parameters': {
                'temperature': temperature,
                'result_format': 'message'
            }
        }

    def _request(self, api_key, base_url, data, timeout=120):
        headers = {
            'Content-Type': 'application/json',
            'Authorization': f'Bearer {api_key}',
        }
        if not self._is_compat_mode(base_url):
            headers['X-DashScope-SSE'] = 'disable'

        response = requests.post(base_url, headers=headers, json=data, timeout=timeout)
        response.raise_for_status()
        result = response.json()

        # 1. DashScope 格式
        if 'output' in result and 'choices' in result['output']:
            return result['output']['choices'][0]['message']['content']
        # 2. OpenAI 标准格式
        if 'choices' in result:
            return result['choices'][0]['message']['content']
        # 3. SiliconFlow / VLLM / 通用兼容格式
        if 'response' in result:
            return result['response']
        if 'text' in result:
            return result['text']
        if 'content' in result:
            return result['content']

        raise Exception(f"API 返回格式异常: {result}")

    def generate_text(self, prompt, temperature=0.7):
        config = self.get_config_from_db()
        api_key = config['api_key']
        base_url = config['base_url']
        model = config['model']

        if not api_key:
            raise Exception("API Key 未配置，请在系统设置中配置 OpenAI API Key")

        timeout = config.get('timeout', 120)
        data = self._build_data(model, [{'role': 'user', 'content': prompt}], temperature, base_url)

        try:
            return self._request(api_key, base_url, data, timeout)
        except requests.exceptions.RequestException as e:
            raise Exception(f"API request failed: {str(e)}")

    def chat(self, messages, temperature=0.7):
        config = self.get_config_from_db()
        api_key = config['api_key']
        base_url = config['base_url']
        model = config['model']

        if not api_key:
            raise Exception("API Key 未配置，请在系统设置中配置 OpenAI API Key")

        timeout = config.get('timeout', 120)
        data = self._build_data(model, messages, temperature, base_url)

        try:
            return self._request(api_key, base_url, data, timeout)
        except Exception as e:
            raise Exception(f"Chat request failed: {str(e)}")