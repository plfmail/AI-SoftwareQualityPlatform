
from flask import Blueprint, request, jsonify
from urllib.parse import unquote
import os
import sys
import csv
import uuid
import re
from datetime import datetime

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services.ai_service import AIService
from config import Config

data_bp = Blueprint('data', __name__)

def get_fresh_ai_service():
    """获取最新的 AI 服务实例（自动选择模型类型）"""
    return AIService.create()

@data_bp.route('/generate', methods=['POST'])
def generate_data():
    """AI 生成测试数据"""
    try:
        data = request.get_json()
        requirement = data.get('requirement', '生成包含10个用户信息的测试数据')
        data_name = data.get('name', f"data_{datetime.now().strftime('%Y%m%d_%H%M%S')}")

        # 生成数据
        prompt = f"""请生成测试数据表格，需求：{requirement}\n要求：\n1. 使用 Markdown 表格格式\n2. 第一行为表头\n3. 数据真实且有意义\n4. 至少包含 10 行数据\n5. 只返回表格内容，不要其他说明"""

        openai_service = get_fresh_ai_service()
        table_content = openai_service.generate_text(prompt)

        # 解析表格并保存为 CSV
        csv_data = _parse_markdown_table(table_content)

        data_id = str(uuid.uuid4())
        csv_path = os.path.join(Config.DATA_DIR, f"{data_name}_{data_id}.csv")

        with open(csv_path, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerows(csv_data)

        return jsonify({
            'success': True,
            'data_id': data_id,
            'name': data_name,
            'path': csv_path,
            'preview': csv_data[:5],  # 前5行预览
            'total_rows': len(csv_data) - 1,
            'created_at': datetime.now().isoformat()
        })

    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@data_bp.route('/list', methods=['GET'])
def list_data():
    """获取数据文件列表"""
    try:
        data_files = []
        if os.path.exists(Config.DATA_DIR):
            for filename in os.listdir(Config.DATA_DIR):
                if filename.endswith(('.csv', '.txt', '.tsv', '.json')):
                    file_path = os.path.join(Config.DATA_DIR, filename)
                    data_files.append({
                        'name': filename,
                        'path': file_path,
                        'size': os.path.getsize(file_path),
                        'modified': datetime.fromtimestamp(os.path.getmtime(file_path)).isoformat()
                    })
        return jsonify({'success': True, 'files': data_files})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@data_bp.route('/preview/<data_id>', methods=['GET'])
def preview_data(data_id):
    """预览数据内容"""
    try:
        data_file = None
        for filename in os.listdir(Config.DATA_DIR):
            if data_id in filename and filename.endswith(('.csv', '.txt', '.tsv', '.json')):
                data_file = os.path.join(Config.DATA_DIR, filename)
                break

        if not data_file or not os.path.exists(data_file):
            return jsonify({'success': False, 'error': '数据文件不存在'}), 404

        ext = os.path.splitext(data_file)[1].lower()
        with open(data_file, 'r', encoding='utf-8') as f:
            raw = f.read()

        if ext == '.json':
            import json as _json
            data = _json.loads(raw)
            if isinstance(data, list) and len(data) > 0 and isinstance(data[0], dict):
                headers = list(data[0].keys())
                rows = [[str(row.get(h, '')) for h in headers] for row in data[:20]]
            elif isinstance(data, list):
                rows = [[str(v) for v in (row if isinstance(row, list) else [row])] for row in data[:20]]
                headers = [f'col{i+1}' for i in range(max(len(r) for r in rows))] if rows else []
            else:
                rows = [[str(data)]]
                headers = ['value']
            return jsonify({'success': True, 'headers': headers, 'data': rows, 'total_rows': len(data) if isinstance(data, list) else 1})
        elif ext in ('.csv', '.tsv'):
            delimiter = '\t' if ext == '.tsv' else ','
            reader = csv.reader(raw.splitlines(), delimiter=delimiter)
            rows = list(reader)
            return jsonify({'success': True, 'headers': rows[0] if rows else [], 'data': rows[1:21] if len(rows) > 1 else [], 'total_rows': len(rows) - 1})
        else:
            lines = [l.strip() for l in raw.splitlines() if l.strip()]
            return jsonify({'success': True, 'headers': ['line'], 'data': [[l] for l in lines[:20]], 'total_rows': len(lines)})

    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@data_bp.route('/upload', methods=['POST'])
def upload_data():
    """上传数据文件"""
    try:
        if 'file' not in request.files:
            return jsonify({'success': False, 'error': '未找到文件'}), 400

        file = request.files['file']
        if file.filename == '':
            return jsonify({'success': False, 'error': '文件名为空'}), 400

        if not file.filename.endswith(('.csv', '.txt', '.tsv', '.json')):
            return jsonify({'success': False, 'error': '只支持 CSV、TXT、TSV、JSON 文件'}), 400

        data_id = str(uuid.uuid4())
        ext = os.path.splitext(file.filename)[1]
        filename = f"{file.filename.rsplit('.', 1)[0]}_{data_id}{ext}"
        file_path = os.path.join(Config.DATA_DIR, filename)
        file.save(file_path)

        return jsonify({
            'success': True,
            'data_id': data_id,
            'name': filename,
            'path': file_path,
            'message': '文件上传成功'
        })

    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@data_bp.route('/delete/<filename>', methods=['DELETE'])
def delete_data(filename):
    """删除数据文件"""
    try:
        # 解码 URL 编码的文件名，防止路径遍历
        filename = unquote(filename)
        # 仅取 basename，防止 ../ 路径穿越
        filename = os.path.basename(filename)
        file_path = os.path.join(Config.DATA_DIR, filename)

        if not os.path.exists(file_path):
            return jsonify({'success': False, 'error': '文件不存在'}), 404

        if not file_path.startswith(os.path.abspath(Config.DATA_DIR)):
            return jsonify({'success': False, 'error': '非法文件路径'}), 400

        os.remove(file_path)
        return jsonify({'success': True, 'message': '删除成功'})

    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


def _parse_markdown_table(content):
    """解析 Markdown 表格为二维数组"""
    lines = content.strip().split('\n')
    rows = []

    for line in lines:
        line = line.strip()
        if line.startswith('|') and line.endswith('|'):
            inner = line[1:-1]
            if all(c in ' -:' for c in inner):
                continue
            cells = [cell.strip().replace('\\|', '|') for cell in re.split(r'(?<!\\)\|', inner)]
            if cells:
                rows.append(cells)

    return rows
