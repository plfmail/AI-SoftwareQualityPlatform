import requests
import os
import json
import time
from abc import ABC, abstractmethod


class AIService(ABC):
    provider = 'openai_compatible'

    def _request_with_retry(self, api_key, base_url, data, timeout=120):
        """
        带指数退避重试的请求封装，专门处理 429 限速和 5xx 瞬时错误。
        重试策略：最多 3 次，退避间隔 1s → 2s → 4s。
        """
        max_retries = 3
        last_error = None
        for attempt in range(max_retries):
            try:
                return self._request(api_key, base_url, data, timeout)
            except requests.exceptions.HTTPError as e:
                status_code = e.response.status_code
                if status_code == 429 or (500 <= status_code < 600):
                    last_error = e
                    if attempt < max_retries - 1:
                        wait = 2 ** attempt  # 1, 2, 4 秒
                        retry_after = e.response.headers.get('Retry-After')
                        if retry_after:
                            try:
                                wait = int(retry_after)
                            except ValueError:
                                pass
                        print(f"[Retry] API 返回 {status_code}，{wait}s 后重试（第 {attempt+1}/{max_retries} 次）")
                        time.sleep(wait)
                        continue
                raise
            except requests.exceptions.RequestException:
                raise
        raise last_error  # 所有重试耗尽

    @abstractmethod
    def generate_text(self, prompt, temperature=0.7):
        pass

    @abstractmethod
    def chat(self, messages, temperature=0.7):
        pass

    def generate_text_stream(self, prompt, temperature=0.7):
        for chunk in self.chat_stream([{'role': 'user', 'content': prompt}], temperature):
            yield chunk

    def chat_stream(self, messages, temperature=0.7):
        result = self.chat(messages, temperature)
        chunk_size = max(1, len(result) // 20)
        for i in range(0, len(result), chunk_size):
            yield result[i:i + chunk_size]

    def get_config_from_db(self):
        if hasattr(self, '_test_config') and self._test_config:
            return self._test_config
        try:
            from models import SystemConfig
            from app import app

            with app.app_context():
                api_key_config = SystemConfig.query.filter_by(config_key='openai_api_key').first()
                base_url_config = SystemConfig.query.filter_by(config_key='openai_base_url').first()
                model_config = SystemConfig.query.filter_by(config_key='openai_model').first()
                timeout_config = SystemConfig.query.filter_by(config_key='openai_timeout').first()
                model_type_config = SystemConfig.query.filter_by(config_key='openai_model_type').first()

            env = self._env_config()
            timeout_val = int(timeout_config.config_value) if timeout_config and timeout_config.config_value else env['timeout']
            model_type = (model_type_config.config_value if model_type_config and model_type_config.config_value else env['model_type'])
            return {
                'api_key': (api_key_config.config_value if api_key_config and api_key_config.config_value else env['api_key']),
                'base_url': (base_url_config.config_value if base_url_config and base_url_config.config_value else env['base_url']),
                'model': (model_config.config_value if model_config and model_config.config_value else env['model']),
                'timeout': timeout_val,
                'model_type': model_type,
            }
        except Exception as e:
            print(f"[ERROR] Failed to read config from database: {e}")
            return self._env_config()

    def _env_config(self):
        return {
            'api_key': os.environ.get('OPENAI_API_KEY', ''),
            'base_url': os.environ.get('OPENAI_BASE_URL', 'https://dashscope.aliyuncs.com/compatible-mode/v1'),
            'model': os.environ.get('MODEL', 'deepseek-v4-pro'),
            'timeout': int(os.environ.get('OPENAI_TIMEOUT', '120')),
            'model_type': os.environ.get('AI_MODEL_TYPE', 'openai_compatible'),
        }

    @staticmethod
    def create():
        config = None
        try:
            config = AIService._read_config_from_db()
        except Exception:
            config = AIService._read_env_config()

        model_type = config.get('model_type', 'openai_compatible')

        providers = {
            'openai_compatible': OpenAICompatibleService,
            'dashscope': DashScopeService,
            'ollama': OllamaService,
            'qianfan': QianFanService,
            'zhipu': ZhiPuService,
        }
        cls = providers.get(model_type, OpenAICompatibleService)
        return cls()

    @staticmethod
    def _read_config_from_db():
        from models import SystemConfig
        from app import app

        with app.app_context():
            api_key_config = SystemConfig.query.filter_by(config_key='openai_api_key').first()
            base_url_config = SystemConfig.query.filter_by(config_key='openai_base_url').first()
            model_config = SystemConfig.query.filter_by(config_key='openai_model').first()
            timeout_config = SystemConfig.query.filter_by(config_key='openai_timeout').first()
            model_type_config = SystemConfig.query.filter_by(config_key='openai_model_type').first()

        timeout_val = int(timeout_config.config_value) if timeout_config and timeout_config.config_value else int(os.environ.get('OPENAI_TIMEOUT', '120'))
        model_type = (model_type_config.config_value if model_type_config and model_type_config.config_value else os.environ.get('AI_MODEL_TYPE', 'openai_compatible'))
        return {
            'api_key': (api_key_config.config_value if api_key_config and api_key_config.config_value else os.environ.get('OPENAI_API_KEY', '')),
            'base_url': (base_url_config.config_value if base_url_config and base_url_config.config_value else os.environ.get('OPENAI_BASE_URL', 'https://dashscope.aliyuncs.com/compatible-mode/v1')),
            'model': (model_config.config_value if model_config and model_config.config_value else os.environ.get('MODEL', 'deepseek-v4-pro')),
            'timeout': timeout_val,
            'model_type': model_type,
        }

    @staticmethod
    def _read_env_config():
        return {
            'api_key': os.environ.get('OPENAI_API_KEY', ''),
            'base_url': os.environ.get('OPENAI_BASE_URL', 'https://dashscope.aliyuncs.com/compatible-mode/v1'),
            'model': os.environ.get('MODEL', 'deepseek-v4-pro'),
            'timeout': int(os.environ.get('OPENAI_TIMEOUT', '120')),
            'model_type': os.environ.get('AI_MODEL_TYPE', 'openai_compatible'),
        }


class OpenAICompatibleService(AIService):
    provider = 'openai_compatible'

    def _ensure_url(self, base_url):
        url = base_url.rstrip('/')
        if '/aigc/' in url:
            return url
        if not url.endswith('/chat/completions'):
            url = url + '/chat/completions'
        return url

    def _build_data(self, model, messages, temperature):
        return {
            'model': model,
            'messages': messages,
            'temperature': temperature,
        }

    def _request(self, api_key, base_url, data, timeout=120):
        url = self._ensure_url(base_url)
        headers = {
            'Content-Type': 'application/json',
            'Authorization': f'Bearer {api_key}',
        }
        response = requests.post(url, headers=headers, json=data, timeout=timeout)
        response.raise_for_status()
        result = response.json()
        if 'choices' in result:
            return result['choices'][0]['message']['content']
        raise Exception(f"API 返回格式异常: {json.dumps(result, ensure_ascii=False)[:500]}")

    def generate_text(self, prompt, temperature=0.7):
        config = self.get_config_from_db()
        if not config['api_key']:
            raise Exception("API Key 未配置，请在系统设置中配置 API Key")
        data = self._build_data(config['model'], [{'role': 'user', 'content': prompt}], temperature)
        try:
            return self._request_with_retry(config['api_key'], config['base_url'], data, config.get('timeout', 120))
        except requests.exceptions.RequestException as e:
            raise Exception(f"API request failed: {str(e)}")

    def chat(self, messages, temperature=0.7):
        config = self.get_config_from_db()
        if not config['api_key']:
            raise Exception("API Key 未配置，请在系统设置中配置 API Key")
        data = self._build_data(config['model'], messages, temperature)
        try:
            return self._request_with_retry(config['api_key'], config['base_url'], data, config.get('timeout', 120))
        except requests.exceptions.RequestException as e:
            raise Exception(f"Chat request failed: {str(e)}")

    def chat_stream(self, messages, temperature=0.7):
        config = self.get_config_from_db()
        if not config['api_key']:
            raise Exception("API Key 未配置，请在系统设置中配置 API Key")
        url = self._ensure_url(config['base_url'])
        headers = {
            'Content-Type': 'application/json',
            'Authorization': f'Bearer {config["api_key"]}',
            'Accept': 'text/event-stream',
        }
        data = self._build_data(config['model'], messages, temperature)
        data['stream'] = True
        try:
            response = requests.post(url, headers=headers, json=data, stream=True, timeout=config.get('timeout', 300))
            response.raise_for_status()
            for line in response.iter_lines(decode_unicode=True):
                if not line:
                    continue
                if line.startswith('data: '):
                    payload = line[6:]
                    if payload.strip() == '[DONE]':
                        break
                    try:
                        chunk = json.loads(payload)
                        delta = chunk.get('choices', [{}])[0].get('delta', {})
                        content = delta.get('content', '')
                        if content:
                            yield content
                    except json.JSONDecodeError:
                        continue
        except requests.exceptions.RequestException as e:
            raise Exception(f"Stream request failed: {str(e)}")

    def generate_text_stream(self, prompt, temperature=0.7):
        for chunk in self.chat_stream([{'role': 'user', 'content': prompt}], temperature):
            yield chunk


class DashScopeService(AIService):
    provider = 'dashscope'

    def _build_data(self, model, messages, temperature, base_url):
        if '/chat/completions' in base_url:
            return {
                'model': model,
                'messages': messages,
                'temperature': temperature,
            }
        return {
            'model': model,
            'input': {'messages': messages},
            'parameters': {
                'temperature': temperature,
                'result_format': 'message',
            },
        }

    def _request(self, api_key, base_url, data, timeout=120):
        headers = {
            'Content-Type': 'application/json',
            'Authorization': f'Bearer {api_key}',
        }
        if '/chat/completions' not in base_url:
            headers['X-DashScope-SSE'] = 'disable'

        response = requests.post(base_url, headers=headers, json=data, timeout=timeout)
        response.raise_for_status()
        result = response.json()

        if 'output' in result and 'choices' in result['output']:
            return result['output']['choices'][0]['message']['content']
        if 'choices' in result:
            return result['choices'][0]['message']['content']
        if 'response' in result:
            return result['response']
        if 'text' in result:
            return result['text']
        if 'content' in result:
            return result['content']

        raise Exception(f"API 返回格式异常: {json.dumps(result, ensure_ascii=False)[:500]}")

    def generate_text(self, prompt, temperature=0.7):
        config = self.get_config_from_db()
        if not config['api_key']:
            raise Exception("API Key 未配置，请在系统设置中配置 API Key")
        data = self._build_data(config['model'], [{'role': 'user', 'content': prompt}], temperature, config['base_url'])
        try:
            return self._request_with_retry(config['api_key'], config['base_url'], data, config.get('timeout', 120))
        except requests.exceptions.RequestException as e:
            raise Exception(f"API request failed: {str(e)}")

    def chat(self, messages, temperature=0.7):
        config = self.get_config_from_db()
        if not config['api_key']:
            raise Exception("API Key 未配置，请在系统设置中配置 API Key")
        data = self._build_data(config['model'], messages, temperature, config['base_url'])
        try:
            return self._request_with_retry(config['api_key'], config['base_url'], data, config.get('timeout', 120))
        except requests.exceptions.RequestException as e:
            raise Exception(f"Chat request failed: {str(e)}")

    def chat_stream(self, messages, temperature=0.7):
        config = self.get_config_from_db()
        if '/chat/completions' in config['base_url']:
            url = config['base_url'].rstrip('/')
            if not url.endswith('/chat/completions'):
                url = url + '/chat/completions'
            headers = {
                'Content-Type': 'application/json',
                'Authorization': f'Bearer {config["api_key"]}',
                'Accept': 'text/event-stream',
            }
            data = {
                'model': config['model'],
                'messages': messages,
                'temperature': temperature,
                'stream': True,
            }
            try:
                response = requests.post(url, headers=headers, json=data, stream=True, timeout=config.get('timeout', 300))
                response.raise_for_status()
                for line in response.iter_lines(decode_unicode=True):
                    if not line:
                        continue
                    if line.startswith('data: '):
                        payload = line[6:]
                        if payload.strip() == '[DONE]':
                            break
                        try:
                            chunk = json.loads(payload)
                            delta = chunk.get('choices', [{}])[0].get('delta', {})
                            content = delta.get('content', '')
                            if content:
                                yield content
                        except json.JSONDecodeError:
                            continue
            except requests.exceptions.RequestException as e:
                raise Exception(f"DashScope stream request failed: {str(e)}")
        else:
            result = self.chat(messages, temperature)
            chunk_size = max(1, len(result) // 20)
            for i in range(0, len(result), chunk_size):
                yield result[i:i + chunk_size]


class OllamaService(AIService):
    provider = 'ollama'

    def _build_data(self, model, messages, temperature):
        return {
            'model': model,
            'messages': messages,
            'temperature': temperature,
            'stream': False,
        }

    def _request(self, api_key, base_url, data, timeout=120):
        url = base_url.rstrip('/')
        if not url.endswith('/api/chat'):
            url = url + '/api/chat'
        headers = {'Content-Type': 'application/json'}
        response = requests.post(url, headers=headers, json=data, timeout=timeout)
        response.raise_for_status()
        result = response.json()
        if 'message' in result and 'content' in result['message']:
            return result['message']['content']
        if 'response' in result:
            return result['response']
        raise Exception(f"Ollama 返回格式异常: {json.dumps(result, ensure_ascii=False)[:500]}")

    def generate_text(self, prompt, temperature=0.7):
        config = self.get_config_from_db()
        data = self._build_data(config['model'], [{'role': 'user', 'content': prompt}], temperature)
        try:
            return self._request(config['api_key'], config['base_url'], data, config.get('timeout', 300))
        except requests.exceptions.RequestException as e:
            raise Exception(f"Ollama request failed: {str(e)}")

    def chat(self, messages, temperature=0.7):
        config = self.get_config_from_db()
        data = self._build_data(config['model'], messages, temperature)
        try:
            return self._request(config['api_key'], config['base_url'], data, config.get('timeout', 300))
        except requests.exceptions.RequestException as e:
            raise Exception(f"Ollama request failed: {str(e)}")


class QianFanService(AIService):
    provider = 'qianfan'
    _access_token = None

    def _get_access_token(self, api_key, secret_key):
        url = 'https://aip.baidubce.com/oauth/2.0/token'
        params = {
            'grant_type': 'client_credentials',
            'client_id': api_key,
            'client_secret': secret_key,
        }
        response = requests.post(url, params=params, timeout=30)
        response.raise_for_status()
        result = response.json()
        if 'access_token' in result:
            return result['access_token']
        raise Exception(f"千帆获取 access_token 失败: {result}")

    def _build_data(self, model, messages, temperature):
        return {
            'model': model,
            'messages': messages,
            'temperature': temperature,
        }

    def _request(self, api_key, base_url, data, timeout=120):
        parts = api_key.split(':', 1)
        if len(parts) == 2:
            access_token = self._get_access_token(parts[0], parts[1])
        else:
            access_token = api_key

        url = base_url.rstrip('/')
        if not url.endswith('/chat/completions'):
            url = url + '/chat/completions'
        if '?' in url:
            url += f'&access_token={access_token}'
        else:
            url += f'?access_token={access_token}'

        headers = {'Content-Type': 'application/json'}
        response = requests.post(url, headers=headers, json=data, timeout=timeout)
        response.raise_for_status()
        result = response.json()
        if 'result' in result:
            return result['result']
        if 'choices' in result:
            return result['choices'][0]['message']['content']
        raise Exception(f"千帆 API 返回格式异常: {json.dumps(result, ensure_ascii=False)[:500]}")

    def generate_text(self, prompt, temperature=0.7):
        config = self.get_config_from_db()
        if not config['api_key']:
            raise Exception("API Key 未配置，请在系统设置中配置 API Key（格式: api_key:secret_key）")
        data = self._build_data(config['model'], [{'role': 'user', 'content': prompt}], temperature)
        try:
            return self._request(config['api_key'], config['base_url'], data, config.get('timeout', 120))
        except requests.exceptions.RequestException as e:
            raise Exception(f"千帆 request failed: {str(e)}")

    def chat(self, messages, temperature=0.7):
        config = self.get_config_from_db()
        if not config['api_key']:
            raise Exception("API Key 未配置")
        data = self._build_data(config['model'], messages, temperature)
        try:
            return self._request(config['api_key'], config['base_url'], data, config.get('timeout', 120))
        except requests.exceptions.RequestException as e:
            raise Exception(f"千帆 request failed: {str(e)}")


class ZhiPuService(AIService):
    provider = 'zhipu'

    def _build_data(self, model, messages, temperature):
        return {
            'model': model,
            'messages': messages,
            'temperature': temperature,
        }

    def _request(self, api_key, base_url, data, timeout=120):
        url = base_url.rstrip('/')
        if not url.endswith('/chat/completions'):
            url = url + '/chat/completions'
        headers = {
            'Content-Type': 'application/json',
            'Authorization': f'Bearer {api_key}',
        }
        response = requests.post(url, headers=headers, json=data, timeout=timeout)
        response.raise_for_status()
        result = response.json()
        if 'choices' in result:
            return result['choices'][0]['message']['content']
        raise Exception(f"智谱 API 返回格式异常: {json.dumps(result, ensure_ascii=False)[:500]}")

    def generate_text(self, prompt, temperature=0.7):
        config = self.get_config_from_db()
        if not config['api_key']:
            raise Exception("API Key 未配置，请在系统设置中配置 API Key")
        data = self._build_data(config['model'], [{'role': 'user', 'content': prompt}], temperature)
        try:
            return self._request(config['api_key'], config['base_url'], data, config.get('timeout', 120))
        except requests.exceptions.RequestException as e:
            raise Exception(f"智谱 request failed: {str(e)}")

    def chat(self, messages, temperature=0.7):
        config = self.get_config_from_db()
        if not config['api_key']:
            raise Exception("API Key 未配置")
        data = self._build_data(config['model'], messages, temperature)
        try:
            return self._request(config['api_key'], config['base_url'], data, config.get('timeout', 120))
        except requests.exceptions.RequestException as e:
            raise Exception(f"智谱 request failed: {str(e)}")