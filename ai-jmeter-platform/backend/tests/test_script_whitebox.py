"""
JMeter 脚本生成 API 白盒测试
测试 /api/script/* 端点的核心功能，特别是多接口支持
"""
import sys
import os
import uuid
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from flask import Flask
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.types import BigInteger


@compiles(BigInteger, 'sqlite')
def _sqlite_bigint_as_integer(type_, compiler, **kw):
    return compiler.visit_INTEGER(type_, **kw)


@pytest.fixture
def app():
    test_app = Flask(__name__)
    test_app.config['TESTING'] = True
    test_app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///:memory:'
    test_app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
    test_app.config['SECRET_KEY'] = 'test-secret'

    from models import db as _db
    _db.init_app(test_app)

    from conftest import _patch_test_app_auth

    from api.script import script_bp as _bp
    test_app.register_blueprint(_bp, url_prefix='/api/script')

    _patch_test_app_auth(test_app)

    with test_app.app_context():
        _db.create_all()
        yield test_app
        _db.drop_all()


@pytest.fixture
def client(app):
    with app.test_client() as c:
        yield c


@pytest.fixture
def app_context(app):
    with app.app_context():
        yield


@pytest.fixture
def db(app):
    from models import db as _db
    return _db


SINGLE_IFACE_REQ = "测试 https://api.example.com/api/users 的 GET 请求"
MULTI_IFACE_REQ = """测试以下接口的登录和订单流程：
POST https://api.example.com/api/login 传入 username 和 password
GET https://api.example.com/api/orders 需要 token 认证
POST https://api.example.com/api/orders 创建新订单"""
HOSTPORT_REQ = "扫描 localhost:8080/api/users 和 localhost:8080/api/login"


class TestDetectInterfaceCount:
    """测试 _detect_interface_count 函数"""

    def _get_func(self):
        from api.script import _detect_interface_count
        return _detect_interface_count

    def test_single_url(self):
        """单个完整 URL 检测为 1"""
        func = self._get_func()
        assert func("https://api.example.com/api/users") == 1

    def test_multi_url(self):
        """多个不同路径 URL 检测为 >1"""
        func = self._get_func()
        assert func(MULTI_IFACE_REQ) >= 2

    def test_method_path_pattern(self):
        """方法+路径组合检测"""
        func = self._get_func()
        assert func("POST /api/login GET /api/orders") == 2

    def test_standalone_paths(self):
        """独立路径检测"""
        func = self._get_func()
        assert func("测试 /api/login 和 /api/register 两个接口") == 2

    def test_host_with_port(self):
        """host:port 后跟路径应能检测"""
        func = self._get_func()
        assert func(HOSTPORT_REQ) == 2

    def test_path_normalization(self):
        """同一路径的 URL 和短写法不应重复计数"""
        func = self._get_func()
        text = "POST /api/login 到 https://api.example.com/api/login"
        assert func(text) == 1

    def test_path_with_params_dedup(self):
        """带参数的相同路径去重"""
        func = self._get_func()
        text = "/api/users 和 /api/users/123 算同一个接口"
        assert func(text) == 1

    def test_no_interface(self):
        """无接口信息返回 0"""
        func = self._get_func()
        assert func("创建一个测试脚本") == 0

    def test_multiple_distinct_paths(self):
        """多个不同接口"""
        func = self._get_func()
        text = "/api/login /api/orders /api/products /api/cart"
        result = func(text)
        assert result >= 3

    def test_method_path_case_insensitive(self):
        """方法名大小写不敏感"""
        func = self._get_func()
        text = "post /api/login GET /api/orders"
        assert func(text) == 2


class TestCleanXmlContent:
    """测试 _clean_xml_content 函数"""

    def _get_func(self):
        from api.script import _clean_xml_content
        return _clean_xml_content

    def test_removes_markdown_fence(self):
        """去掉 markdown xml 标记"""
        func = self._get_func()
        content = """```xml
<?xml version="1.0"?>
<jmeterTestPlan version="1.2">
</jmeterTestPlan>
```"""
        result = func(content)
        assert '```' not in result
        assert 'jmeterTestPlan' in result

    def test_adds_xml_declaration(self):
        """无声明时自动添加"""
        func = self._get_func()
        content = '<jmeterTestPlan version="1.2"></jmeterTestPlan>'
        result = func(content)
        assert result.startswith('<?xml')

    def test_valid_jmeter_content(self):
        """有效 JMeter 内容通过"""
        func = self._get_func()
        content = '<?xml version="1.0"?>\n<jmeterTestPlan version="1.2" properties="5.0"></jmeterTestPlan>'
        result = func(content)
        assert 'jmeterTestPlan' in result

    def test_empty_content_raises(self):
        """空内容抛 ValueError"""
        func = self._get_func()
        with pytest.raises(ValueError, match='jmeterTestPlan'):
            func('')

    def test_no_jmeter_raises(self):
        """无 jmeterTestPlan 抛 ValueError"""
        func = self._get_func()
        with pytest.raises(ValueError, match='jmeterTestPlan'):
            func('<?xml version="1.0"?>\n<root>hello</root>')

    def test_only_markdown_raises(self):
        """只有 markdown 标记抛异常"""
        func = self._get_func()
        with pytest.raises(ValueError):
            func('```xml\n```')

    def test_strips_leading_noise(self):
        """去掉 <?xml 之前的随机文字"""
        func = self._get_func()
        content = 'Here is the script:\n<?xml version="1.0"?>\n<jmeterTestPlan>test</jmeterTestPlan>'
        result = func(content)
        assert result.startswith('<?xml')
        assert 'Here is the script' not in result

    def test_preserves_single_interface_template(self):
        """完整单接口模板内容能通过"""
        func = self._get_func()
        content = '<?xml version="1.0"?>\n<jmeterTestPlan version="1.2" properties="5.0" jmeter="5.6.3">\n  <hashTree>\n    <TestPlan testname="test"/>\n    <hashTree/>\n  </hashTree>\n</jmeterTestPlan>'
        result = func(content)
        assert 'TestPlan' in result


class TestScriptGenerate:
    """测试 /api/script/generate 端点"""

    def test_missing_requirement(self, client):
        """requirement 为空返回 400"""
        response = client.post('/api/script/generate', json={})
        assert response.status_code == 400

    def test_no_interface_detected(self, client):
        """无接口检测返回 200 + error"""
        response = client.post('/api/script/generate', json={
            'requirement': '创建一个性能测试脚本',
            'name': f'no_iface_test_{uuid.uuid4().hex[:8]}'
        })
        assert response.status_code in (200, 400)
        data = response.get_json()
        assert data['success'] is False

    def test_single_interface_generates(self, client, monkeypatch, app_context):
        """单接口需求走单接口模板"""
        def mock_generate_text(self, prompt):
            return '<?xml version="1.0"?>\n<jmeterTestPlan version="1.2"><hashTree><TestPlan testname="test"/></hashTree></jmeterTestPlan>'

        from services import openai_service
        monkeypatch.setattr(openai_service.OpenAIService, 'generate_text', mock_generate_text)

        response = client.post('/api/script/generate', json={
            'requirement': '测试 GET https://api.example.com/api/users',
            'name': f'single_iface_test_{uuid.uuid4().hex[:8]}'
        })
        assert response.status_code == 200
        data = response.get_json()
        assert data['success'] is True
        assert 'script_id' in data

    def test_multi_interface_generates(self, client, monkeypatch, app_context):
        """多接口需求走多接口模板"""
        def mock_generate_text(self, prompt):
            return '<?xml version="1.0"?>\n<jmeterTestPlan version="1.2"><hashTree><TestPlan testname="test"/></hashTree></jmeterTestPlan>'

        from services import openai_service
        monkeypatch.setattr(openai_service.OpenAIService, 'generate_text', mock_generate_text)

        response = client.post('/api/script/generate', json={
            'requirement': MULTI_IFACE_REQ,
            'name': f'multi_iface_test_{uuid.uuid4().hex[:8]}'
        })
        assert response.status_code == 200
        data = response.get_json()
        assert data['success'] is True

    def test_generate_includes_generation_time(self, client, monkeypatch, app_context):
        """generation_time 被正确记录"""
        def mock_generate_text(self, prompt):
            return '<?xml version="1.0"?>\n<jmeterTestPlan version="1.2"><hashTree><TestPlan testname="test"/></hashTree></jmeterTestPlan>'

        from services import openai_service
        monkeypatch.setattr(openai_service.OpenAIService, 'generate_text', mock_generate_text)

        response = client.post('/api/script/generate', json={
            'requirement': 'POST /api/login',
            'name': f'time_test_{uuid.uuid4().hex[:8]}'
        })
        assert response.status_code == 200
        data = response.get_json()
        assert 'generation_time' in data
        assert data['generation_time'] >= 0

    def test_generate_saves_to_db(self, client, monkeypatch, app_context):
        """生成后写入 ScriptGenerationHistory"""
        def mock_generate_text(self, prompt):
            return '<?xml version="1.0"?>\n<jmeterTestPlan version="1.2"><hashTree><TestPlan testname="test"/></hashTree></jmeterTestPlan>'

        from services import openai_service
        monkeypatch.setattr(openai_service.OpenAIService, 'generate_text', mock_generate_text)

        response = client.post('/api/script/generate', json={
            'requirement': 'GET /api/users',
            'name': f'db_save_test_{uuid.uuid4().hex[:8]}'
        })
        assert response.status_code == 200

        from models import ScriptGenerationHistory
        record = ScriptGenerationHistory.query.filter_by(status='success').first()
        assert record is not None

    def test_duplicate_name_blocks(self, client, monkeypatch, app_context):
        """重名生成被拦截"""
        def mock_generate_text(self, prompt):
            return '<?xml version="1.0"?>\n<jmeterTestPlan version="1.2"><hashTree><TestPlan testname="test"/></hashTree></jmeterTestPlan>'

        from services import openai_service
        monkeypatch.setattr(openai_service.OpenAIService, 'generate_text', mock_generate_text)

        dup_name = f'dup_test_{uuid.uuid4().hex[:8]}'
        response = client.post('/api/script/generate', json={
            'requirement': 'GET /api/users',
            'name': dup_name
        })
        assert response.status_code == 200

        response = client.post('/api/script/generate', json={
            'requirement': 'POST /api/login',
            'name': dup_name
        })
        assert response.status_code in (200, 409)
        data = response.get_json()
        assert data['success'] is False

    def test_empty_ai_response_handled(self, client, monkeypatch, app_context):
        """AI 返回空内容时应返回错误"""
        def mock_generate_text(self, prompt):
            return ''

        from services import openai_service
        monkeypatch.setattr(openai_service.OpenAIService, 'generate_text', mock_generate_text)

        response = client.post('/api/script/generate', json={
            'requirement': 'GET /api/users',
            'name': f'empty_ai_test_{uuid.uuid4().hex[:8]}'
        })
        assert response.status_code == 500
        data = response.get_json()
        assert data['success'] is False

    def test_ai_returns_gibberish(self, client, monkeypatch, app_context):
        """AI 返回非 XML 内容应返回错误"""
        def mock_generate_text(self, prompt):
            return 'Hello, I am an AI! No XML here.'

        from services import openai_service
        monkeypatch.setattr(openai_service.OpenAIService, 'generate_text', mock_generate_text)

        response = client.post('/api/script/generate', json={
            'requirement': 'GET /api/users',
            'name': f'garbage_test_{uuid.uuid4().hex[:8]}'
        })
        assert response.status_code == 500
        data = response.get_json()
        assert data['success'] is False

    def test_multi_interface_prompt_includes_transaction_controller(self, client, monkeypatch, app_context):
        """多接口模板包含 Transaction Controller 指令"""
        captured_prompt = [None]

        def mock_generate_text(self, prompt):
            captured_prompt[0] = prompt
            return '<?xml version="1.0"?>\n<jmeterTestPlan version="1.2"><hashTree><TestPlan testname="test"/></hashTree></jmeterTestPlan>'

        from services import openai_service
        monkeypatch.setattr(openai_service.OpenAIService, 'generate_text', mock_generate_text)

        client.post('/api/script/generate', json={
            'requirement': MULTI_IFACE_REQ,
            'name': f'tc_test_{uuid.uuid4().hex[:8]}'
        })
        assert 'Transaction Controller' in captured_prompt[0]
        assert 'JSONPostProcessor' in captured_prompt[0]

    def test_single_interface_prompt_no_transaction_controller(self, client, monkeypatch, app_context):
        """单接口模板不含 Transaction Controller"""
        captured_prompt = [None]

        def mock_generate_text(self, prompt):
            captured_prompt[0] = prompt
            return '<?xml version="1.0"?>\n<jmeterTestPlan version="1.2"><hashTree><TestPlan testname="test"/></hashTree></jmeterTestPlan>'

        from services import openai_service
        monkeypatch.setattr(openai_service.OpenAIService, 'generate_text', mock_generate_text)

        client.post('/api/script/generate', json={
            'requirement': 'GET https://api.example.com/api/status',
            'name': f'single_test_{uuid.uuid4().hex[:8]}'
        })
        assert 'Transaction Controller' not in captured_prompt[0]

    def test_hostport_input_detects_multi(self, client, monkeypatch, app_context):
        """host:port 格式需求检测为多接口"""
        def mock_generate_text(self, prompt):
            return '<?xml version="1.0"?>\n<jmeterTestPlan version="1.2"><hashTree><TestPlan testname="test"/></hashTree></jmeterTestPlan>'

        from services import openai_service
        monkeypatch.setattr(openai_service.OpenAIService, 'generate_text', mock_generate_text)

        response = client.post('/api/script/generate', json={
            'requirement': HOSTPORT_REQ,
            'name': f'hostport_test_{uuid.uuid4().hex[:8]}'
        })
        assert response.status_code == 200

    def test_failed_generation_creates_failure_record(self, client, monkeypatch, app_context):
        """生成失败时记录失败历史"""
        def mock_generate_text(self, prompt):
            raise Exception("API timeout")

        from services import openai_service
        monkeypatch.setattr(openai_service.OpenAIService, 'generate_text', mock_generate_text)

        client.post('/api/script/generate', json={
            'requirement': 'GET /api/test',
            'name': f'fail_record_test_{uuid.uuid4().hex[:8]}'
        })

        from models import ScriptGenerationHistory
        record = ScriptGenerationHistory.query.filter_by(status='failed').first()
        assert record is not None
