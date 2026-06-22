"""
Prompt 模板 API 白盒测试
测试 /api/prompt/* 端点的核心功能，重点关注分类管理模块
"""
import sys
import os
import pytest
import json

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

    from api.prompt import prompt_bp as _prompt_bp
    test_app.register_blueprint(_prompt_bp, url_prefix='/api/prompt')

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


# ============================================================
# 分类管理接口测试
# ============================================================

class TestPromptCategories:
    """测试 /api/prompt/categories 分类管理接口"""

    def test_list_categories_auto_init(self, client):
        """获取分类列表时，若配置不存在应自动初始化"""
        response = client.get('/api/prompt/categories')
        assert response.status_code == 200
        data = response.get_json()
        assert data['success'] is True
        assert len(data['categories']) == 6
        
        # 验证系统分类存在
        codes = [c['code'] for c in data['categories']]
        assert 'jmeter_single' in codes
        assert 'jmeter_multi' in codes
        assert 'nmap' in codes
        
        # 验证系统分类标记
        system_cats = [c for c in data['categories'] if c['system'] is True]
        assert len(system_cats) == 3

    def test_list_categories_from_db(self, client, app_context, db):
        """分类列表应从 system_configs 读取已持久化的配置"""
        from models import SystemConfig
        custom_map = {
            "jmeter_single": {"label": "JMeter 单接口", "color": "blue", "system": True},
            "custom_new": {"label": "我的新分类", "color": "green", "system": False}
        }
        cfg = SystemConfig(
            config_key='prompt_category_map',
            config_value=json.dumps(custom_map, ensure_ascii=False),
            config_type='json',
            category='prompt',
            is_editable=True
        )
        db.session.add(cfg)
        db.session.commit()

        response = client.get('/api/prompt/categories')
        data = response.get_json()
        assert data['success'] is True
        assert len(data['categories']) == 2
        codes = [c['code'] for c in data['categories']]
        assert 'custom_new' in codes
        assert 'jmeter_multi' not in codes  # 未在配置中，不应出现

    def test_create_category_success(self, client):
        """创建自定义分类成功"""
        response = client.post('/api/prompt/categories', json={
            'code': 'my_category',
            'label': '我的分类',
            'color': 'red'
        })
        assert response.status_code == 200
        data = response.get_json()
        assert data['success'] is True
        assert data['code'] == 'my_category'
        assert data['label'] == '我的分类'
        assert data['color'] == 'red'

    def test_create_category_missing_code(self, client):
        """code 为空时应返回 400"""
        response = client.post('/api/prompt/categories', json={
            'label': '我的分类',
            'color': 'red'
        })
        assert response.status_code == 400
        data = response.get_json()
        assert data['success'] is False
        assert '代码不能为空' in data['error']

    def test_create_category_missing_label(self, client):
        """label 为空时应返回 400"""
        response = client.post('/api/prompt/categories', json={
            'code': 'my_category',
            'color': 'red'
        })
        assert response.status_code == 400
        data = response.get_json()
        assert data['success'] is False
        assert '名称不能为空' in data['error']

    def test_create_category_invalid_code(self, client):
        """code 包含非法字符时应返回 400"""
        response = client.post('/api/prompt/categories', json={
            'code': 'My-Category!',
            'label': '我的分类',
            'color': 'red'
        })
        assert response.status_code == 400
        data = response.get_json()
        assert data['success'] is False
        assert '只能包含小写字母' in data['error']

    def test_create_category_duplicate(self, client):
        """创建重复 code 的分类应返回 409"""
        client.post('/api/prompt/categories', json={
            'code': 'dup_category',
            'label': '重复分类',
            'color': 'red'
        })
        response = client.post('/api/prompt/categories', json={
            'code': 'dup_category',
            'label': '另一个',
            'color': 'blue'
        })
        assert response.status_code == 409
        data = response.get_json()
        assert data['success'] is False
        assert '已存在' in data['error']

    def test_update_category_success(self, client):
        """修改自定义分类的显示名和颜色"""
        client.post('/api/prompt/categories', json={
            'code': 'upd_category',
            'label': '旧名称',
            'color': 'red'
        })
        response = client.put('/api/prompt/categories/upd_category', json={
            'label': '新名称',
            'color': 'green'
        })
        assert response.status_code == 200
        data = response.get_json()
        assert data['success'] is True
        assert data['label'] == '新名称'
        assert data['color'] == 'green'

    def test_update_system_category_allowed(self, client):
        """修改系统分类的 label/color 应被允许"""
        response = client.put('/api/prompt/categories/jmeter_single', json={
            'label': 'JMeter 单接口（已改名）',
            'color': 'cyan'
        })
        assert response.status_code == 200
        data = response.get_json()
        assert data['success'] is True
        assert data['label'] == 'JMeter 单接口（已改名）'

    def test_update_nonexistent_category(self, client):
        """修改不存在的分类应返回 404"""
        response = client.put('/api/prompt/categories/not_exist', json={
            'label': '不存在'
        })
        assert response.status_code == 404
        data = response.get_json()
        assert data['success'] is False

    def test_delete_custom_category_success(self, client):
        """删除没有模板的自定义分类应成功"""
        client.post('/api/prompt/categories', json={
            'code': 'del_category',
            'label': '待删除',
            'color': 'red'
        })
        response = client.delete('/api/prompt/categories/del_category')
        assert response.status_code == 200
        data = response.get_json()
        assert data['success'] is True
        assert '已删除' in data['message']

    def test_delete_system_category_forbidden(self, client):
        """删除系统分类应返回 403"""
        response = client.delete('/api/prompt/categories/jmeter_single')
        assert response.status_code == 403
        data = response.get_json()
        assert data['success'] is False
        assert '系统分类不可删除' in data['error']

    def test_delete_category_with_templates_blocked(self, client, app_context, db):
        """删除有模板的分类应返回 409"""
        from models import PromptTemplate
        # 先创建分类
        client.post('/api/prompt/categories', json={
            'code': 'has_template',
            'label': '有模板的分类',
            'color': 'purple'
        })
        # 再创建一个属于该分类的模板
        tpl = PromptTemplate(
            name='测试模板',
            category='has_template',
            content='test content',
            is_active=True
        )
        db.session.add(tpl)
        db.session.commit()

        response = client.delete('/api/prompt/categories/has_template')
        assert response.status_code == 409
        data = response.get_json()
        assert data['success'] is False
        assert '存在模板' in data['error']

    def test_delete_nonexistent_category(self, client):
        """删除不存在的分类应返回 404"""
        response = client.delete('/api/prompt/categories/not_exist')
        assert response.status_code == 404
        data = response.get_json()
        assert data['success'] is False


# ============================================================
# Prompt 模板接口测试（与分类联动）
# ============================================================

class TestPromptTemplateCRUD:
    """测试 Prompt 模板的 CRUD，重点验证分类校验"""

    def test_create_template_with_invalid_category(self, client):
        """使用无效分类创建模板应返回 400"""
        response = client.post('/api/prompt', json={
            'name': '测试模板',
            'category': 'nonexistent_category',
            'content': 'test content'
        })
        assert response.status_code == 400
        data = response.get_json()
        assert data['success'] is False
        assert '无效分类' in data['error']

    def test_create_template_with_valid_custom_category(self, client):
        """使用有效自定义分类创建模板应成功"""
        # 先创建分类
        client.post('/api/prompt/categories', json={
            'code': 'valid_cat',
            'label': '有效分类',
            'color': 'gold'
        })
        response = client.post('/api/prompt', json={
            'name': '测试模板',
            'category': 'valid_cat',
            'content': 'test content'
        })
        assert response.status_code == 200
        data = response.get_json()
        assert data['success'] is True
        assert data['template']['category'] == 'valid_cat'

    def test_update_template_category(self, client, app_context, db):
        """更新模板分类时校验新分类有效性"""
        from models import PromptTemplate
        tpl = PromptTemplate(name='原模板', category='custom', content='old', is_active=True)
        db.session.add(tpl)
        db.session.commit()

        # 无效分类
        response = client.put(f'/api/prompt/{tpl.id}', json={
            'category': 'bad_cat'
        })
        assert response.status_code == 400
        data = response.get_json()
        assert data['success'] is False
        assert '无效分类' in data['error']

        # 有效分类
        response = client.put(f'/api/prompt/{tpl.id}', json={
            'category': 'nmap'
        })
        assert response.status_code == 200
        data = response.get_json()
        assert data['success'] is True
        assert data['template']['category'] == 'nmap'


# ============================================================
# 内部函数测试
# ============================================================

class TestPromptInternal:
    """测试内部辅助函数"""

    def test_get_category_map_auto_init(self, app, app_context):
        """_get_category_map 在配置不存在时应自动初始化"""
        from api.prompt import _get_category_map
        category_map = _get_category_map()
        assert 'jmeter_single' in category_map
        assert 'jmeter_multi' in category_map
        assert 'nmap' in category_map
        assert category_map['jmeter_single']['system'] is True

    def test_set_and_get_category_map(self, app, app_context, db):
        """_set_category_map 和 _get_category_map 应能正确读写"""
        from api.prompt import _set_category_map, _get_category_map
        test_map = {
            'cat_a': {'label': '分类A', 'color': 'blue', 'system': True},
            'cat_b': {'label': '分类B', 'color': 'green', 'system': False}
        }
        _set_category_map(test_map)
        result = _get_category_map()
        assert result['cat_a']['label'] == '分类A'
        assert result['cat_b']['system'] is False

    def test_ensure_defaults_idempotent(self, app, app_context, db):
        """_ensure_defaults 多次调用不应重复创建默认模板"""
        from api.prompt import _ensure_defaults
        from models import PromptTemplate
        
        _ensure_defaults()
        count1 = PromptTemplate.query.filter_by(is_default=True).count()
        assert count1 == 3

        _ensure_defaults()
        count2 = PromptTemplate.query.filter_by(is_default=True).count()
        assert count2 == 3  # 不应增加


# ============================================================
# 边界和异常测试
# ============================================================

class TestPromptEdgeCases:
    """边界和异常场景"""

    def test_create_category_empty_code(self, client):
        """code 为空字符串"""
        response = client.post('/api/prompt/categories', json={
            'code': '',
            'label': '空代码',
            'color': 'red'
        })
        assert response.status_code == 400

    def test_create_category_whitespace_code(self, client):
        """code 仅包含空白字符"""
        response = client.post('/api/prompt/categories', json={
            'code': '   ',
            'label': '空白代码',
            'color': 'red'
        })
        assert response.status_code == 400

    def test_list_categories_persists_after_delete(self, client):
        """删除自定义分类后不应影响系统分类"""
        # 创建再删除
        client.post('/api/prompt/categories', json={
            'code': 'temp_cat',
            'label': '临时',
            'color': 'red'
        })
        client.delete('/api/prompt/categories/temp_cat')

        response = client.get('/api/prompt/categories')
        data = response.get_json()
        codes = [c['code'] for c in data['categories']]
        assert 'jmeter_single' in codes
        assert 'jmeter_multi' in codes
        assert 'nmap' in codes
        assert 'temp_cat' not in codes
