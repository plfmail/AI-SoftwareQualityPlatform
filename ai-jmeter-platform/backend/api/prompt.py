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
SYSTEM_CATEGORIES = ['jmeter_single', 'jmeter_multi', 'nmap']

DEFAULT_CATEGORY_MAP = {
    "jmeter_single": {"label": "JMeter 单接口", "color": "blue", "system": True},
    "jmeter_multi": {"label": "JMeter 多接口", "color": "geekblue", "system": True},
    "nmap": {"label": "Nmap NSE", "color": "orange", "system": True},
    "jmeter_perf":  {"label": "JMeter 性能测试", "color": "green",   "system": False},
    "jmeter_auth":  {"label": "JMeter 认证测试", "color": "cyan",   "system": False},
    "jmeter_data":  {"label": "JMeter 数据驱动", "color": "lime",   "system": False},
    "jmeter_proto": {"label": "JMeter 特殊协议", "color": "gold",   "system": False},
    "nmap_web":    {"label": "Nmap Web安全",   "color": "red",    "system": False},
    "nmap_net":    {"label": "Nmap 网络协议",  "color": "orange", "system": False},
    "nmap_iot":    {"label": "Nmap IoT/工控",  "color": "purple", "system": False},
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
        'name': 'Nmap NSE 脚本生成',
        'category': 'nmap',
        'description': 'Nmap NSE Lua 脚本生成模板',
        'content': '''请根据以下扫描需求，生成一个完整的 Nmap NSE Lua 脚本。

## 扫描需求
{requirement}

## NSE 脚本必须遵循的结构
### 1. 元数据 (Metadata): description / author / license / categories
### 2. 执行规则 (Rule) - 四选一: portrule / hostrule / prerule / postrule
### 3. 动作函数 (Action): 核心检测逻辑
参考库: shortport / http / stdnse / sslcert / ssh2 / smb

直接输出 Lua 代码'''
    },
    {
        'name': 'REST API 基础功能测试',
        'category': 'jmeter_single',
        'description': '标准 RESTful API 接口功能测试模板',
        'content': '''请根据以下需求，生成一个 JMeter 5.6.3 REST API 测试脚本。

## 需求
{requirement}

## 要求
1. 配置 HTTP 请求头（Content-Type、Accept 等）
2. 添加 JSON Path 或正则断言验证响应
3. 设置合理的超时时间
4. 添加 View Results Tree 和 Summary Report

直接输出 XML 内容'''
    },
    {
        'name': '多接口组合场景测试（带事务聚合）',
        'category': 'jmeter_multi',
        'description': '多接口链路测试，含 Transaction Controller 和变量传递',
        'content': '''请根据以下需求，生成一个 JMeter 5.6.3 多接口场景测试脚本。

## 需求
{requirement}

## 要求
1. 使用 Transaction Controller 对相关接口分组
2. 接口间使用 JSON Extractor 或 Regular Expression Extractor 传递变量
3. 有状态场景添加 HTTP Cookie Manager
4. 每个 Sampler 配置独立的断言

直接输出 XML 内容'''
    },
    {
        'name': 'JWT Token 认证流程 + 关联测试',
        'category': 'jmeter_multi',
        'description': '含 JWT/Token 认证提取和传递的测试模板',
        'content': '''请根据以下需求，生成一个包含认证流程的 JMeter 5.6.3 测试脚本。

## 需求
{requirement}

## 要求
1. 先调用登录/认证接口获取 Token
2. 使用 JSON Extractor 提取 Token
3. 后续接口在 HTTP Header Manager 中使用 Bearer ${token}
4. 添加断言验证认证是否成功

直接输出 XML 内容'''
    },
    {
        'name': '数据参数化：CSV 驱动压力测试',
        'category': 'jmeter_data',
        'description': '从 CSV 文件读取测试数据实现参数化',
        'content': '''请根据以下需求，生成一个 JMeter 5.6.3 CSV 参数化测试脚本。

## 需求
{requirement}

## 要求
1. 使用 CSV Data Set Config 读取测试数据文件
2. 配置变量名与文件中列对应
3. 线程组设置合适的循环次数（与 CSV 行数匹配）
4. 取样器中使用 ${变量名} 引用 CSV 数据

直接输出 XML 内容'''
    },
    {
        'name': '数据库（JDBC）性能测试',
        'category': 'jmeter_perf',
        'description': '使用 JDBC Connection Configuration 执行数据库查询测试',
        'content': '''请根据以下需求，生成一个 JMeter 5.6.3 JDBC 数据库测试脚本。

## 需求
{requirement}

## 要求
1. 配置 JDBC Connection Configuration（连接池、URL、驱动、用户名密码）
2. 使用 JDBC Request 执行 SQL 查询
3. 添加 Response Assertion 验证查询结果
4. 配置 Summary Report 收集性能指标

直接输出 XML 内容'''
    },
    {
        'name': '分布式负载测试（Master-Slave 架构）',
        'category': 'jmeter_perf',
        'description': '配置 JMeter 分布式执行模式的测试模板',
        'content': '''请根据以下需求，生成一个 JMeter 5.6.3 分布式测试脚本。

## 需求
{requirement}

## 要求
1. 线程组配置高并发参数（适合分布式执行）
2. 添加 DNS Cache Manager 减少 DNS 开销
3. 使用 Constant Throughput Timer 控制吞吐量
4. 关闭不必要的监听器（分布式模式建议用 CLI 生成报告）

直接输出 XML 内容'''
    },
    {
        'name': '性能基准测试（Benchmark）',
        'category': 'jmeter_perf',
        'description': '设定多级并发阶梯的性能基准测试模板',
        'content': '''请根据以下需求，生成一个 JMeter 5.6.3 性能基准测试脚本。

## 需求
{requirement}

## 要求
1. 使用 Stepping Thread Group 或 Ultimate Thread Group 实现阶梯加压
2. 各阶段设置不同的并发数
3. 添加 Response Time Over Time 和 Transactions per Second 图表监听器
4. 配置 Summary Report 记录各阶段指标

直接输出 XML 内容'''
    },
    {
        'name': 'WebSocket 压力测试',
        'category': 'jmeter_proto',
        'description': 'JMeter WebSocket 协议测试模板',
        'content': '''请根据以下需求，生成一个 JMeter 5.6.3 WebSocket 测试脚本。

## 需求
{requirement}

## 要求
1. 使用 WebSocket Open Connection 建立连接
2. 使用 WebSocket request-response Sampler 收发消息
3. 添加 Text Assertion 验证响应内容
4. 测试结束后用 WebSocket Close 关闭连接

直接输出 XML 内容'''
    },
    {
        'name': 'gRPC 接口测试',
        'category': 'jmeter_proto',
        'description': 'JMeter gRPC 协议测试模板',
        'content': '''请根据以下需求，生成一个 JMeter 5.6.3 gRPC 测试脚本。

## 需求
{requirement}

## 要求
1. 使用 gRPC Request Sampler 调用远程方法
2. 配置 gRPC Channel 连接参数（host、port、TLS）
3. 添加 protobuf 消息体定义
4. 使用 Response Assertion 验证 gRPC 返回值

直接输出 XML 内容'''
    },
    {
        'name': 'MQTT IoT 消息队列测试',
        'category': 'jmeter_proto',
        'description': 'JMeter MQTT 协议性能测试模板',
        'content': '''请根据以下需求，生成一个 JMeter 5.6.3 MQTT 测试脚本。

## 需求
{requirement}

## 要求
1. 使用 MQTT Connect 建立 broker 连接
2. 配置 MQTT Pub Sampler 发布消息
3. 配置 MQTT Sub Sampler 订阅主题
4. 添加 JSR223 Assertion 验证接收到的消息内容

直接输出 XML 内容'''
    },
    {
        'name': 'GraphQL API 测试',
        'category': 'jmeter_proto',
        'description': 'JMeter GraphQL 查询和变更测试模板',
        'content': '''请根据以下需求，生成一个 JMeter 5.6.3 GraphQL 测试脚本。

## 需求
{requirement}

## 要求
1. 使用 HTTP Request 发送 POST 请求到 GraphQL endpoint
2. Body 中使用标准的 GraphQL query/mutation 语法
3. 使用 JSON Assertion 验证响应中的 data 和 errors 字段
4. 添加 HTTP Header Manager 设置 Content-Type: application/json

直接输出 XML 内容'''
    },
    {
        'name': 'Kafka 协议测试',
        'category': 'jmeter_proto',
        'description': 'JMeter Kafka 消息队列测试模板',
        'content': '''请根据以下需求，生成一个 JMeter 5.6.3 Kafka 测试脚本。

## 需求
{requirement}

## 要求
1. 使用 Kafka Producer Sampler 发送消息到指定 topic
2. 配置 Kafka Consumer Sampler 消费消息
3. 添加消息 key 和 value 的序列化配置
4. 使用 JSR223 Assertion 验证消费到的消息

直接输出 XML 内容'''
    },
    {
        'name': 'Redis 缓存测试',
        'category': 'jmeter_proto',
        'description': 'JMeter Redis 数据操作测试模板',
        'content': '''请根据以下需求，生成一个 JMeter 5.6.3 Redis 测试脚本。

## 需求
{requirement}

## 要求
1. 使用 Redis Data Set 或 JSR223 Sampler 连接 Redis
2. 设置 GET/SET/DEL 等操作命令
3. 添加断言验证 Redis 返回值
4. 配置连接池参数

直接输出 XML 内容'''
    },
    {
        'name': 'LDAP 目录服务测试',
        'category': 'jmeter_proto',
        'description': 'JMeter LDAP 认证和查询测试模板',
        'content': '''请根据以下需求，生成一个 JMeter 5.6.3 LDAP 测试脚本。

## 需求
{requirement}

## 要求
1. 使用 LDAP Request Sampler 配置连接参数
2. 设置 Search Base 和 Search Filter
3. 添加 Response Assertion 验证查询结果
4. 如需认证，配置 LDAP Extended Request 绑定用户

直接输出 XML 内容'''
    },
    {
        'name': 'SFTP 文件传输测试',
        'category': 'jmeter_proto',
        'description': 'JMeter SFTP/SSH 文件传输测试模板',
        'content': '''请根据以下需求，生成一个 JMeter 5.6.3 SFTP 测试脚本。

## 需求
{requirement}

## 要求
1. 使用 SSH SFTP Sampler 配置连接信息
2. 设置上传 (put) 或下载 (get) 操作
3. 配置源文件和目标文件路径
4. 添加断言验证传输状态

直接输出 XML 内容'''
    },
    {
        'name': 'Nmap 扫描结果转 JMeter 脚本',
        'category': 'nmap',
        'description': '将 Nmap 扫描结果转化为 JMeter 性能测试脚本',
        'content': '''请根据以下 Nmap 扫描结果，生成对应的 JMeter 5.6.3 性能测试脚本。

## 扫描结果
{requirement}

## 要求
1. 为每个开放端口创建对应的 HTTP/TCP Sampler
2. 根据识别到的服务类型选择正确的协议和参数
3. 使用 Transaction Controller 组织所有请求
4. 添加 Summary Report 收集性能数据

直接输出 XML 内容'''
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
    """确保默认模板存在，缺失则补充"""
    for item in DEFAULT_PROMPTS:
        exists = PromptTemplate.query.filter_by(name=item['name'], is_default=True).first()
        if not exists:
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
        return jsonify({'success': True, 'templates': [t.to_dict() for t in templates]})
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
            created_by=g.current_user.id if getattr(g, 'current_user', None) else None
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
