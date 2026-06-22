from flask import Blueprint, request, jsonify, g
import os
import sys
import json
import re
from datetime import datetime

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from models import db, PromptTemplate, SystemConfig
from services.ai_service import AIService
from api.auth import login_required

prompt_bp = Blueprint('prompt', __name__)

# 系统分类（不可删除）
SYSTEM_CATEGORIES = ['jmeter_single', 'jmeter_multi', 'pytest']

DEFAULT_CATEGORY_MAP = {
    "jmeter_single": {"label": "JMeter 单接口", "color": "blue", "system": True},
    "jmeter_multi": {"label": "JMeter 多接口", "color": "geekblue", "system": True},
    "pytest": {"label": "pytest NSE", "color": "orange", "system": True},
    "jmeter_perf":  {"label": "JMeter 性能测试", "color": "green",   "system": False},
    "jmeter_auth":  {"label": "JMeter 认证测试", "color": "cyan",   "system": False},
    "jmeter_data":  {"label": "JMeter 数据驱动", "color": "lime",   "system": False},
    "jmeter_proto": {"label": "JMeter 特殊协议", "color": "gold",   "system": False},
    "pytest_web":    {"label": "pytest Web安全",   "color": "red",    "system": False},
    "pytest_net":    {"label": "pytest 网络协议",  "color": "orange", "system": False},
    "pytest_iot":    {"label": "pytest IoT/工控",  "color": "purple", "system": False},
    "analyze": {"label": "脚本分析", "color": "purple", "system": False},
    "security": {"label": "安全分析", "color": "red", "system": False},
    "custom": {"label": "自定义", "color": "default", "system": False}
}

DEFAULT_PROMPTS = [
    {
        'name': '单接口脚本生成',
        'category': 'jmeter_single',
        'description': 'JMeter 单接口 5 步标准模板',
        'content': '''请严格按照以下 5 个标准步骤，为我生成一个 JMeter 5.6.3 版本的完整测试计划 XML 脚本。

## 需求描述
{requirement}

## 必须遵循的 5 个标准步骤
### 步骤 1：创建测试计划 (Test Plan)
### 步骤 2：配置线程组 (Thread Group)
### 步骤 3：添加取样器 (Sampler)
### 步骤 4：设置断言 (Assertion)
### 步骤 5：添加监听器 (Listener)

## 输出要求
只返回 XML 内容，不要包含任何 markdown 代码块标记'''
    },
    {
        'name': '多接口脚本生成',
        'category': 'jmeter_multi',
        'description': 'JMeter 多接口链路测试模板（含变量提取）',
        'content': '''请严格按照以下 5 个标准步骤，为我生成一个 JMeter 5.6.3 版本的多接口性能测试计划 XML 脚本。

## 需求描述
{requirement}

## 必须遵循的 5 个标准步骤
### 步骤 1：创建测试计划 (Test Plan)
### 步骤 2：配置线程组 (Thread Group)
### 步骤 3：添加取样器组 (Sampler Group) — 多个取样器用 Transaction Controller 分组
### 步骤 3.5：配置变量提取器（JSON Post Processor / 正则提取器）用于接口间数据传递
### 步骤 4：为每个取样器添加断言
### 步骤 5：添加监听器 (Listener)

## 多接口场景额外要求
有依赖关系的接口之间必须配置变量提取器，有状态场景必须添加 HTTP Cookie Manager

只返回 XML 内容'''
    },
    {
        'name': 'pytest NSE 脚本生成',
        'category': 'pytest',
        'description': 'pytest NSE Lua 脚本生成模板',
        'content': '''请根据以下扫描需求，生成一个完整的 pytest NSE Lua 脚本。

## 扫描需求
{requirement}

## NSE 脚本必须遵循的结构
### 1. 元数据 (Metadata): description / author / license / categories
### 2. 执行规则 (Rule) - 四选一: portrule / hostrule / prerule / postrule
### 3. 动作函数 (Action): 核心检测逻辑
参考库: shortport / http / stdnse / sslcert / ssh2 / smb

直接输出 Lua 代码'''
    },
]


def _get_category_map():
    """从 system_configs 获取分类映射，不存在则自动初始化"""
    try:
        cfg = SystemConfig.query.filter_by(config_key='prompt_category_map').first()
        if cfg and cfg.config_value:
            return json.loads(cfg.config_value)
    except Exception:
        pass
    # 不存在则初始化
    _set_category_map(DEFAULT_CATEGORY_MAP)
    return DEFAULT_CATEGORY_MAP.copy()


def _set_category_map(category_map):
    """保存分类映射到 system_configs"""
    try:
        cfg = SystemConfig.query.filter_by(config_key='prompt_category_map').first()
        if cfg:
            cfg.config_value = json.dumps(category_map, ensure_ascii=False)
        else:
            cfg = SystemConfig(
                config_key='prompt_category_map',
                config_value=json.dumps(category_map, ensure_ascii=False),
                config_type='json',
                category='prompt',
                description='Prompt模板分类映射',
                is_editable=True
            )
            db.session.add(cfg)
        db.session.commit()
    except Exception:
        db.session.rollback()


def _ensure_defaults():
    """确保默认模板存在"""
    if PromptTemplate.query.filter_by(is_default=True).count() > 0:
        return
    for item in DEFAULT_PROMPTS:
        t = PromptTemplate(
            name=item['name'],
            category=item['category'],
            is_default=True,
            is_active=True,
            description=item['description'],
            content=item['content']
        )
        db.session.add(t)
    db.session.commit()


@prompt_bp.route('/categories', methods=['GET'])
def list_categories():
    """获取所有分类"""
    try:
        category_map = _get_category_map()
        categories = [
            {
                'code': k,
                'label': v.get('label', k),
                'color': v.get('color', 'default'),
                'system': v.get('system', False)
            }
            for k, v in category_map.items()
        ]
        return jsonify({'success': True, 'categories': categories})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@prompt_bp.route('/categories', methods=['POST'])
def create_category():
    """新增自定义分类"""
    try:
        data = request.get_json()
        code = data.get('code', '').strip().lower()
        label = data.get('label', '').strip()
        color = data.get('color', 'default').strip()

        if not code:
            return jsonify({'success': False, 'error': '分类代码不能为空'}), 400
        if not label:
            return jsonify({'success': False, 'error': '分类名称不能为空'}), 400
        if not re.match(r'^[a-z0-9_]+$', code):
            return jsonify({'success': False, 'error': '分类代码只能包含小写字母、数字和下划线'}), 400

        category_map = _get_category_map()
        if code in category_map:
            return jsonify({'success': False, 'error': '分类代码已存在'}), 409

        category_map[code] = {'label': label, 'color': color, 'system': False}
        _set_category_map(category_map)

        return jsonify({'success': True, 'code': code, 'label': label, 'color': color})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500


@prompt_bp.route('/categories/<code>', methods=['PUT'])
def update_category(code):
    """修改分类显示名或颜色（系统分类只允许改 label/color，不可改 code）"""
    try:
        data = request.get_json()
        category_map = _get_category_map()
        code = code.strip().lower()

        if code not in category_map:
            return jsonify({'success': False, 'error': '分类不存在'}), 404

        if data.get('label'):
            category_map[code]['label'] = data['label'].strip()
        if data.get('color'):
            category_map[code]['color'] = data['color'].strip()

        _set_category_map(category_map)
        return jsonify({'success': True, 'code': code, **category_map[code]})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500


@prompt_bp.route('/categories/<code>', methods=['DELETE'])
def delete_category(code):
    """删除自定义分类（系统分类不可删除）"""
    try:
        code = code.strip().lower()
        category_map = _get_category_map()

        if code not in category_map:
            return jsonify({'success': False, 'error': '分类不存在'}), 404

        if category_map[code].get('system', False):
            return jsonify({'success': False, 'error': '系统分类不可删除'}), 403

        # 检查该分类下是否有模板
        if PromptTemplate.query.filter_by(category=code, is_active=True).count() > 0:
            return jsonify({'success': False, 'error': '该分类下存在模板，请先迁移或删除模板'}), 409

        del category_map[code]
        _set_category_map(category_map)

        return jsonify({'success': True, 'message': '分类已删除'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500


@prompt_bp.route('/list', methods=['GET'])
def list_templates():
    try:
        _ensure_defaults()
        category = request.args.get('category', '').strip()
        query = PromptTemplate.query.filter_by(is_active=True)
        if category:
            query = query.filter_by(category=category)
        templates = query.order_by(PromptTemplate.id.asc()).all()
        from models import User
        user_ids = set(t.created_by for t in templates if t.created_by)
        user_map = {}
        if user_ids:
            for u in User.query.filter(User.id.in_(list(user_ids))).all():
                user_map[u.id] = u.username
        result = []
        for t in templates:
            d = t.to_dict()
            d['created_by_name'] = user_map.get(t.created_by, '-')
            result.append(d)
        return jsonify({'success': True, 'templates': result})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@prompt_bp.route('/<int:template_id>', methods=['GET'])
def get_template(template_id):
    try:
        t = PromptTemplate.query.get(template_id)
        if not t:
            return jsonify({'success': False, 'error': '模板不存在'}), 404
        return jsonify({'success': True, 'template': t.to_dict()})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@prompt_bp.route('', methods=['POST'])
@login_required
def create_template():
    try:
        data = request.get_json()
        name = data.get('name', '').strip()
        if not name:
            return jsonify({'success': False, 'error': '模板名称不能为空'}), 400

        category = data.get('category', 'custom').strip()
        category_map = _get_category_map()
        if category not in category_map:
            return jsonify({'success': False, 'error': f'无效分类，可选: {list(category_map.keys())}'}), 400

        t = PromptTemplate(
            name=name,
            category=category,
            content=data.get('content', ''),
            description=data.get('description', ''),
            is_default=False,
            is_active=True,
            created_by=(lambda u: u.id if u else None)(getattr(g, 'current_user', None))
        )
        db.session.add(t)
        db.session.commit()
        return jsonify({'success': True, 'template': t.to_dict()})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500


@prompt_bp.route('/<int:template_id>', methods=['PUT'])
def update_template(template_id):
    try:
        t = PromptTemplate.query.get(template_id)
        if not t:
            return jsonify({'success': False, 'error': '模板不存在'}), 404

        data = request.get_json()
        if data.get('name'):
            t.name = data['name'].strip()
        if data.get('category'):
            category_map = _get_category_map()
            if data['category'] not in category_map:
                return jsonify({'success': False, 'error': f'无效分类'}), 400
            t.category = data['category']
        if 'content' in data:
            t.content = data['content']
        if 'description' in data:
            t.description = data['description']

        db.session.commit()
        return jsonify({'success': True, 'template': t.to_dict()})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500


@prompt_bp.route('/<int:template_id>', methods=['DELETE'])
def delete_template(template_id):
    try:
        t = PromptTemplate.query.get(template_id)
        if not t:
            return jsonify({'success': False, 'error': '模板不存在'}), 404

        db.session.delete(t)
        db.session.commit()
        return jsonify({'success': True, 'message': '已删除'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500


@prompt_bp.route('/generate', methods=['POST'])
def generate_prompt():
    try:
        data = request.get_json()
        requirement = data.get('requirement', '').strip()
        category = data.get('category', 'custom')
        if not requirement:
            return jsonify({'success': False, 'error': '请提供 Prompt 需求描述'}), 400

        prompt = f"请根据以下需求，生成一个 AI Prompt 模板。模板中使用 {requirement} 作为用户输入的占位符。\n\n需求：{requirement}\n\n分类：{category}\n\n要求：输出的 prompt 模板应清晰定义角色、任务步骤、输出格式。直接输出模板内容，不要额外解释。"
        ai = AIService.create()
        content = ai.generate_text(prompt)
        return jsonify({'success': True, 'content': content})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@prompt_bp.route('/export', methods=['GET'])
def export_templates():
    try:
        templates = PromptTemplate.query.filter_by(is_active=True).order_by(PromptTemplate.id.asc()).all()
        return jsonify({'success': True, 'templates': [t.to_dict() for t in templates]})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@prompt_bp.route('/import', methods=['POST'])
def import_templates():
    try:
        data = request.get_json()
        items = data.get('templates', [])
        count = 0
        for item in items:
            if not item.get('name') or not item.get('content'):
                continue
            if PromptTemplate.query.filter_by(name=item['name'], category=item.get('category', 'custom')).first():
                continue
            t = PromptTemplate(
                name=item['name'],
                category=item.get('category', 'custom'),
                content=item.get('content', ''),
                description=item.get('description', ''),
                is_default=False,
                is_active=True
            )
            db.session.add(t)
            count += 1
        db.session.commit()
        return jsonify({'success': True, 'imported': count})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500
