"""
Nmap API 白盒测试
测试 /api/nmap/* 端点的核心功能
"""
import sys
import os
import pytest
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.types import BigInteger


@compiles(BigInteger, 'sqlite')
def _sqlite_bigint_as_integer(type_, compiler, **kw):
    return compiler.visit_INTEGER(type_, **kw)


@pytest.fixture
def app():
    """创建测试应用"""
    test_app = Flask(__name__)
    test_app.config['TESTING'] = True
    test_app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///:memory:'
    test_app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
    test_app.config['SECRET_KEY'] = 'test-secret'

    from models import db as _db
    _db.init_app(test_app)

    from conftest import _patch_test_app_auth

    from api.nmap import nmap_bp as _nmap_bp
    test_app.register_blueprint(_nmap_bp, url_prefix='/api/nmap')

    _patch_test_app_auth(test_app)

    with test_app.app_context():
        _db.create_all()
        yield test_app
        _db.drop_all()


@pytest.fixture
def client(app):
    """创建测试客户端"""
    with app.test_client() as c:
        yield c


@pytest.fixture
def db(app):
    """获取数据库实例"""
    from models import db as _db
    return _db


@pytest.fixture
def app_context(app):
    """应用上下文"""
    with app.app_context():
        yield


@pytest.fixture
def sample_nmap_script():
    """示例 NSE 脚本内容"""
    return '''local http = require "http"
local shortport = require "shortport"

description = [[检测 HTTP 服务]]
author = "Test"
license = "Same as Nmap"
categories = {"discovery", "safe"}

portrule = shortport.http

action = function(host, port)
    return "HTTP Service Detected"
end
'''


class TestNmapGenerate:
    """测试 /api/nmap/generate"""

    def test_generate_missing_requirement(self, client):
        """requirement 为空时应返回 400"""
        response = client.post('/api/nmap/generate', json={})
        assert response.status_code == 400
        data = response.get_json()
        assert data['success'] is False
        assert 'requirement' in data['error'].lower()

    def test_generate_success(self, client, sample_nmap_script, monkeypatch, app_context):
        """测试成功生成脚本"""
        def mock_generate_text(prompt):
            return sample_nmap_script

        from services import openai_service
        monkeypatch.setattr(openai_service.OpenAIService, 'generate_text', mock_generate_text)

        response = client.post('/api/nmap/generate', json={
            'requirement': '扫描 HTTP 服务',
            'name': 'test_http_scan'
        })
        assert response.status_code == 200
        data = response.get_json()
        assert data['success'] is True
        assert 'scan_id' in data
        assert 'content' in data

    def test_generate_saves_to_database(self, client, sample_nmap_script, monkeypatch, app_context):
        """测试生成后保存到数据库"""
        def mock_generate_text(prompt):
            return sample_nmap_script

        from services import openai_service
        monkeypatch.setattr(openai_service.OpenAIService, 'generate_text', mock_generate_text)

        response = client.post('/api/nmap/generate', json={
            'requirement': '扫描 HTTP 服务',
            'name': 'test_db_save'
        })
        assert response.status_code == 200
        data = response.get_json()

        from models import NmapScan
        record = NmapScan.query.filter_by(scan_id=data['scan_id']).first()
        assert record is not None
        assert record.name == 'test_db_save'
        assert record.status == 'generated'


class TestNmapList:
    """测试 /api/nmap/list"""

    def test_list_empty(self, client):
        """测试空列表"""
        response = client.get('/api/nmap/list')
        assert response.status_code == 200
        data = response.get_json()
        assert data['success'] is True
        assert data['scripts'] == []
        assert data['total'] == 0

    def test_list_with_scripts(self, client, app_context, db):
        """测试有脚本时返回列表"""
        from models import NmapScan
        record = NmapScan(
            scan_id='test-id-123',
            name='test_script',
            target='',
            script_content='local test = "hello"',
            script_path='/tmp/test.nse',
            status='generated'
        )
        db.session.add(record)
        db.session.commit()

        response = client.get('/api/nmap/list')
        assert response.status_code == 200
        data = response.get_json()
        assert data['success'] is True
        assert len(data['scripts']) == 1
        assert data['scripts'][0]['name'] == 'test_script'

    def test_list_with_keyword(self, client, app_context, db):
        """测试关键字过滤"""
        from models import NmapScan
        db.session.add(NmapScan(scan_id='id1', name='http_scan', target='', script_content='', script_path='/tmp/a.nse', status='generated'))
        db.session.add(NmapScan(scan_id='id2', name='ssh_scan', target='', script_content='', script_path='/tmp/b.nse', status='generated'))
        db.session.commit()

        response = client.get('/api/nmap/list?keyword=http')
        data = response.get_json()
        assert len(data['scripts']) == 1
        assert 'http' in data['scripts'][0]['name']


class TestNmapDelete:
    """测试 /api/nmap/<scan_id> DELETE"""

    def test_delete_nonexistent(self, client):
        """删除不存在的脚本返回 404"""
        response = client.delete('/api/nmap/nonexistent-id')
        assert response.status_code == 404
        data = response.get_json()
        assert data['success'] is False

    def test_delete_success(self, client, app_context, db):
        """测试成功删除"""
        from models import NmapScan
        record = NmapScan(
            scan_id='delete-test-id',
            name='to_delete',
            target='',
            script_content='test',
            script_path='/tmp/test.nse',
            status='generated'
        )
        db.session.add(record)
        db.session.commit()

        response = client.delete('/api/nmap/delete-test-id')
        assert response.status_code == 200
        data = response.get_json()
        assert data['success'] is True

        record = NmapScan.query.filter_by(scan_id='delete-test-id').first()
        assert record.status == 'deleted'


class TestNmapImport:
    """测试 /api/nmap/import"""

    def test_import_empty_content(self, client):
        """导入空内容返回 400"""
        response = client.post('/api/nmap/import', json={'content': ''})
        assert response.status_code == 400

    def test_import_invalid_script(self, client):
        """导入无效脚本（缺少必需结构）返回 400"""
        response = client.post('/api/nmap/import', json={
            'content': 'local x = 1'
        })
        assert response.status_code == 400

    def test_import_success(self, client, sample_nmap_script):
        """测试成功导入"""
        response = client.post('/api/nmap/import', json={
            'content': sample_nmap_script,
            'filename': 'imported.nse'
        })
        assert response.status_code == 200
        data = response.get_json()
        assert data['success'] is True


class TestNmapExecute:
    """测试 /api/nmap/execute"""

    def test_execute_missing_params(self, client):
        """缺少必要参数返回 400"""
        response = client.post('/api/nmap/execute', json={})
        assert response.status_code == 400
        data = response.get_json()
        assert data['success'] is False

    def test_execute_missing_target(self, client):
        """缺少 target 返回 400"""
        response = client.post('/api/nmap/execute', json={
            'scan_id': 'some-id'
        })
        assert response.status_code == 400

    def test_execute_missing_scan_id(self, client):
        """缺少 scan_id 返回 400"""
        response = client.post('/api/nmap/execute', json={
            'target': '192.168.1.1'
        })
        assert response.status_code == 400

    def test_execute_script_not_found(self, client):
        """脚本不存在返回 404"""
        response = client.post('/api/nmap/execute', json={
            'scan_id': 'nonexistent-script-id',
            'target': '192.168.1.1'
        })
        assert response.status_code == 404


class TestNmapResult:
    """测试 /api/nmap/result/<execution_id>"""

    def test_result_not_found(self, client):
        """结果不存在返回 404"""
        response = client.get('/api/nmap/result/nonexistent-exec-id')
        assert response.status_code == 404


class TestNmapStatus:
    """测试 /api/nmap/status/<execution_id>"""

    def test_status_not_found(self, client):
        """状态不存在返回 404"""
        response = client.get('/api/nmap/status/nonexistent-exec-id')
        assert response.status_code == 404


class TestConfigNmap:
    """测试 /api/config 中的 nmap 相关端点"""

    def test_test_nmap_missing_path(self, client):
        """路径为空返回 400"""
        response = client.post('/api/config/test/nmap', json={})
        assert response.status_code == 400
        data = response.get_json()
        assert data['success'] is False
        assert data['error_type'] == 'missing_path'

    def test_test_nmap_file_not_found(self, client):
        """文件不存在返回 400"""
        response = client.post('/api/config/test/nmap', json={
            'nmap_path': '/nonexistent/nmap'
        })
        assert response.status_code == 400
        data = response.get_json()
        assert data['error_type'] == 'file_not_found'

    def test_save_nmap_empty_path(self, client):
        """保存空路径返回 400"""
        response = client.post('/api/config/save/nmap', json={'path': ''})
        assert response.status_code == 400

    def test_save_nmap_success(self, client, app_context):
        """测试保存 nmap 路径到数据库"""
        response = client.post('/api/config/save/nmap', json={
            'path': '/usr/bin/nmap'
        })
        assert response.status_code == 200
        data = response.get_json()
        assert data['success'] is True

        from models import SystemConfig
        config = SystemConfig.query.filter_by(config_key='nmap_path').first()
        assert config is not None
        assert config.config_value == '/usr/bin/nmap'

    def test_export_includes_nmap(self, client, app_context, db):
        """导出配置包含 nmap"""
        from models import SystemConfig
        db.session.add(SystemConfig(config_key='nmap_path', config_value='/custom/nmap', category='nmap'))
        db.session.commit()

        response = client.get('/api/config/export')
        assert response.status_code == 200
        data = response.get_json()
        assert 'nmap' in data['config']
        assert data['config']['nmap']['path'] == '/custom/nmap'

    def test_import_includes_nmap(self, client, app_context, db):
        """导入配置包含 nmap"""
        response = client.post('/api/config/import', json={
            'config': {
                'openai': {'api_key': 'sk-test', 'base_url': 'http://test', 'model': 'test'},
                'jmeter': {'path': '/jmeter'},
                'nmap': {'path': '/nmap/path'},
                'database': {}
            }
        })
        assert response.status_code == 200

        from models import SystemConfig
        config = SystemConfig.query.filter_by(config_key='nmap_path').first()
        assert config is not None
        assert config.config_value == '/nmap/path'


class TestCleanNseScript:
    """测试 _clean_nse_script 函数"""

    def _get_func(self):
        from api.nmap import _clean_nse_script
        return _clean_nse_script

    def test_valid_script_with_portrule(self):
        """有 description + portrule 的脚本应通过"""
        func = self._get_func()
        content = '''description = [[HTTP Detection]]
portrule = shortport.http
action = function(host, port)
    return "ok"
end'''
        result = func(content)
        assert 'description' in result
        assert 'portrule' in result

    def test_valid_script_with_hostrule(self):
        """有 description + hostrule 的脚本应通过"""
        func = self._get_func()
        content = '''description = [[Host Scan]]
hostrule = function(host) return true end
action = function(host, port) return "ok" end'''
        result = func(content)
        assert 'hostrule' in result

    def test_valid_script_with_prerule(self):
        """有 description + prerule 的脚本应通过"""
        func = self._get_func()
        content = '''description = [[Pre-scan setup]]
prerule = function() return true end
action = function(host, port) return "ok" end'''
        result = func(content)
        assert 'prerule' in result

    def test_valid_script_with_postrule(self):
        """有 description + postrule 的脚本应通过"""
        func = self._get_func()
        content = '''description = [[Post-scan report]]
postrule = function() return true end
action = function(host, port) return "ok" end'''
        result = func(content)
        assert 'postrule' in result

    def test_missing_description_raises(self):
        """缺少 description 应抛出 ValueError，错误信息含 '无'"""
        func = self._get_func()
        content = '''portrule = shortport.http
action = function(host, port) return "ok" end'''
        with pytest.raises(ValueError, match='description=无'):
            func(content)

    def test_missing_rule_raises(self):
        """缺少 rule 应抛出 ValueError，错误信息含 *rule=无"""
        func = self._get_func()
        content = '''description = [[Test Script]]
action = function(host, port) return "ok" end'''
        with pytest.raises(ValueError, match=r'\*rule=无'):
            func(content)

    def test_both_missing_raises(self):
        """description 和 rule 都缺"""
        func = self._get_func()
        content = 'action = function(host, port) return "ok" end'
        with pytest.raises(ValueError):
            func(content)

    def test_strips_markdown_lua_fence(self):
        """去掉 ```lua 前缀"""
        func = self._get_func()
        content = '''```lua
description = [[Test]]
portrule = shortport.http
action = function(host, port) return "ok" end
```'''
        result = func(content)
        assert not result.startswith('```')

    def test_strips_markdown_nse_fence(self):
        """去掉 ```nse 前缀"""
        func = self._get_func()
        content = '''```nse
description = [[Test]]
portrule = function() return true end
action = function() return "ok" end
```'''
        result = func(content)
        assert 'portrule' in result
        assert '```' not in result

    def test_rule_case_insensitive_in_content(self):
        """rule 关键字出现在注释中也算具备（现实检验逻辑）"""
        func = self._get_func()
        content = '''-- PortRule is mentioned here
description = [[Test]]
portrule = shortport.http
action = function(host, port) return "ok" end'''
        result = func(content)
        assert result is not None


class TestNmapGetScript:
    """测试 GET /api/nmap/<scan_id>"""

    def test_get_nonexistent_script(self, client):
        """获取不存在的脚本返回 404"""
        response = client.get('/api/nmap/nonexistent-id')
        assert response.status_code == 404
        data = response.get_json()
        assert data['success'] is False

    def test_get_existing_script(self, client, app_context, db):
        """获取存在的脚本返回完整内容"""
        from models import NmapScan
        record = NmapScan(
            scan_id='get-test-id',
            name='get_test_script',
            target='192.168.1.1',
            script_content='portrule = shortport.http\naction = function() return "ok" end',
            script_path='/tmp/get_test.nse',
            status='generated'
        )
        db.session.add(record)
        db.session.commit()

        response = client.get('/api/nmap/get-test-id')
        assert response.status_code == 200
        data = response.get_json()
        assert data['success'] is True
        assert data['name'] == 'get_test_script'
        assert 'script_content' in data['content']


class TestGenerateJmeterSuggestions:
    """测试 _generate_jmeter_suggestions 函数"""

    NSE_XML_RESULT = '''<?xml version="1.0"?>
<nmaprun>
  <host>
    <address addr="192.168.1.100" addrtype="ipv4"/>
    <hostnames><hostname name="web.example.com"/></hostnames>
    <ports>
      <port portid="80" protocol="tcp">
        <state>open</state>
        <service name="http"/>
      </port>
      <port portid="22" protocol="tcp">
        <state>open</state>
        <service name="ssh"/>
      </port>
    </ports>
  </host>
</nmaprun>'''

    def test_http_service_generates_http_suggestion(self):
        from api.nmap import _generate_jmeter_suggestions
        suggestions = _generate_jmeter_suggestions(self.NSE_XML_RESULT)
        http_sug = [s for s in suggestions if s['service'] == 'http']
        assert len(http_sug) == 1
        assert http_sug[0]['jmeter_test']['type'] == 'HTTP'
        assert ':80' in http_sug[0]['jmeter_test']['url']

    def test_ssh_service_generates_tcp_suggestion(self):
        from api.nmap import _generate_jmeter_suggestions
        suggestions = _generate_jmeter_suggestions(self.NSE_XML_RESULT)
        ssh_sug = [s for s in suggestions if s['service'] == 'ssh']
        assert len(ssh_sug) == 1
        assert ssh_sug[0]['jmeter_test']['type'] == 'TCP'

    def test_closed_ports_excluded(self):
        from api.nmap import _generate_jmeter_suggestions
        xml_with_closed = '''<?xml version="1.0"?>
<nmaprun>
  <host>
    <address addr="192.168.1.100" addrtype="ipv4"/>
    <ports>
      <port portid="25" protocol="tcp">
        <state>closed</state>
        <service name="smtp"/>
      </port>
      <port portid="80" protocol="tcp">
        <state>open</state>
        <service name="http"/>
      </port>
    </ports>
  </host>
</nmaprun>'''
        suggestions = _generate_jmeter_suggestions(xml_with_closed)
        assert len(suggestions) == 1
        assert suggestions[0]['port'] == '80'

    def test_invalid_xml_returns_error(self):
        from api.nmap import _generate_jmeter_suggestions
        suggestions = _generate_jmeter_suggestions('<invalid>')
        assert len(suggestions) == 1
        assert 'error' in suggestions[0]
        assert 'XML 解析失败' in suggestions[0]['error']

    def test_empty_xml_no_suggestions(self):
        from api.nmap import _generate_jmeter_suggestions
        suggestions = _generate_jmeter_suggestions('<nmaprun></nmaprun>')
        assert suggestions == []


class TestNmapResultWithData:
    """测试 /api/nmap/result 有数据时的情况"""

    def test_result_running_status(self, client):
        """测试 running 状态的扫描结果"""
        import api.nmap as nmap_module
        saved = nmap_module._scan_results_store.copy()
        nmap_module._scan_results_store.clear()
        nmap_module._scan_results_store['scan-exec-1'] = {'status': 'running', 'target': '192.168.1.1'}
        try:
            response = client.get('/api/nmap/result/scan-exec-1')
            assert response.status_code == 200
            data = response.get_json()
            assert data['status'] == 'running'
        finally:
            nmap_module._scan_results_store.clear()
            nmap_module._scan_results_store.update(saved)

    def test_result_completed_with_xml(self, client):
        """测试已完成且有 XML 结果的扫描"""
        import api.nmap as nmap_module
        saved = nmap_module._scan_results_store.copy()
        nmap_module._scan_results_store.clear()
        xml_data = '''<?xml version="1.0"?>
<nmaprun>
  <host>
    <address addr="10.0.0.1" addrtype="ipv4"/>
    <ports>
      <port portid="443" protocol="tcp">
        <state>open</state>
        <service name="https"/>
      </port>
    </ports>
  </host>
</nmaprun>'''
        nmap_module._scan_results_store['scan-exec-2'] = {
            'status': 'completed',
            'target': '10.0.0.1',
            'stdout': 'Nmap scan report',
            'stderr': '',
            'xml_result': xml_data,
            'return_code': 0
        }
        try:
            response = client.get('/api/nmap/result/scan-exec-2')
            assert response.status_code == 200
            data = response.get_json()
            assert data['status'] == 'completed'
            assert 'jmeter_suggestions' in data
            assert len(data['jmeter_suggestions']) > 0
        finally:
            nmap_module._scan_results_store.clear()
            nmap_module._scan_results_store.update(saved)

    def test_result_failed_status(self, client):
        """测试失败状态的扫描结果"""
        import api.nmap as nmap_module
        saved = nmap_module._scan_results_store.copy()
        nmap_module._scan_results_store.clear()
        nmap_module._scan_results_store['scan-exec-3'] = {
            'status': 'failed',
            'target': '192.168.1.1',
            'stderr': 'Permission denied',
            'stdout': ''
        }
        try:
            response = client.get('/api/nmap/result/scan-exec-3')
            assert response.status_code == 200
            data = response.get_json()
            assert data['status'] == 'failed'
        finally:
            nmap_module._scan_results_store.clear()
            nmap_module._scan_results_store.update(saved)


class TestNmapStatusWithData:
    """测试 /api/nmap/status 有数据时的情况"""

    def test_status_running(self, client):
        """测试 running 状态"""
        import api.nmap as nmap_module
        saved = nmap_module._scan_results_store.copy()
        nmap_module._scan_results_store.clear()
        nmap_module._scan_results_store['exec-1'] = {'status': 'running'}
        try:
            response = client.get('/api/nmap/status/exec-1')
            assert response.status_code == 200
            assert response.get_json()['status'] == 'running'
        finally:
            nmap_module._scan_results_store.clear()
            nmap_module._scan_results_store.update(saved)

    def test_status_completed(self, client):
        """测试 completed 状态"""
        import api.nmap as nmap_module
        saved = nmap_module._scan_results_store.copy()
        nmap_module._scan_results_store.clear()
        nmap_module._scan_results_store['exec-2'] = {'status': 'completed'}
        try:
            response = client.get('/api/nmap/status/exec-2')
            assert response.status_code == 200
            assert response.get_json()['status'] == 'completed'
        finally:
            nmap_module._scan_results_store.clear()
            nmap_module._scan_results_store.update(saved)

    def test_status_failed(self, client):
        """测试 failed 状态"""
        import api.nmap as nmap_module
        saved = nmap_module._scan_results_store.copy()
        nmap_module._scan_results_store.clear()
        nmap_module._scan_results_store['exec-3'] = {'status': 'failed', 'error': 'nmap not found'}
        try:
            response = client.get('/api/nmap/status/exec-3')
            assert response.status_code == 200
            assert response.get_json()['status'] == 'failed'
        finally:
            nmap_module._scan_results_store.clear()
            nmap_module._scan_results_store.update(saved)