from flask import Blueprint, jsonify
import os
import sys
from datetime import datetime

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from models import PytestScript, PlaywrightScript, User
from config import Config

dashboard_bp = Blueprint('dashboard', __name__)


def _count_by_type(model, generated_status=None):
    try:
        total = model.query.count()
        if generated_status:
            completed = model.query.filter(model.status.in_(generated_status)).count()
        else:
            completed = model.query.filter(model.status == 'completed').count()
        failed = model.query.filter(model.status == 'failed').count()

        running_count = 0
        stalled_count = 0

        active_tasks = model.query.filter(~model.status.in_(['completed', 'failed'])).all()
        for task in active_tasks:
            if task.status in ('running', 'analyzing', 'reporting', 'validating'):
                running_count += 1
            else:
                stalled_count += 1

        return {
            'total': total,
            'completed': completed,
            'failed': failed,
            'running': running_count,
            'stalled': stalled_count
        }
    except Exception:
        return {'total': 0, 'completed': 0, 'failed': 0, 'running': 0, 'stalled': 0}


def _count_reports():
    count = 0
    if os.path.exists(Config.REPORT_DIR):
        count = sum(1 for f in os.listdir(Config.REPORT_DIR) if f.endswith('.html'))
    return count


@dashboard_bp.route('/stats', methods=['GET'])
def get_stats():
    try:
        # Playwright 测试脚本统计：'generated' 表示已生成
        playwright = _count_by_type(PlaywrightScript, generated_status=['generated'])
        # Pyunit 测试统计：'generated' 表示已生成
        pyunit = _count_by_type(PytestScript, generated_status=['generated'])

        # 报告数：统计所有脚本数
        reports = PlaywrightScript.query.count() + PytestScript.query.count()

        total_merged = {
            'total': playwright['total'] + pyunit['total'],
            'completed': playwright['completed'] + pyunit['completed'],
            'failed': playwright['failed'] + pyunit['failed'],
            'running': playwright['running'] + pyunit['running'],
            'stalled': playwright['stalled'] + pyunit['stalled']
        }

        return jsonify({
            'success': True,
            'Playwright': playwright,
            'Pyunit': pyunit,
            'total': total_merged,
            'reports': reports
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


def _get_task_list(page=1, page_size=8):
    """获取合并的任务列表，并标记挂起状态"""
    try:
        from models import db
        # 获取 Playwright 脚本总数和列表
        pw_total = PlaywrightScript.query.count()
        pw_query = PlaywrightScript.query.order_by(PlaywrightScript.created_at.desc())
        # 获取 Pyunit 脚本总数和列表
        py_total = PytestScript.query.count()
        py_query = PytestScript.query.order_by(PytestScript.created_at.desc())

        # 总记录数
        total = pw_total + py_total

        # 取所有数据（因为要跨表排序），取的时候多取一些以保证分页准确
        limit = (page_size * 3) if page_size < 50 else 200  # 最多取200条
        playwright_scripts = pw_query.limit(limit).all()
        pyunit_tasks = py_query.limit(limit).all()

        user_ids = set()
        for s in playwright_scripts:
            if s.created_by:
                user_ids.add(s.created_by)
        for s in pyunit_tasks:
            if s.created_by:
                user_ids.add(s.created_by)
        user_map = {}
        if user_ids:
            for u in User.query.filter(User.id.in_(list(user_ids))).all():
                user_map[u.id] = u.username

        merged = []
        for s in playwright_scripts:
            merged.append({
                'test_id': s.script_id,
                'test_name': s.name,
                'status': s.status,
                'progress': 0,
                'created_at': s.created_at.isoformat() if s.created_at else None,
                'task_type': 'Playwright',
                'created_by': s.created_by or '-',
                'created_by_name': user_map.get(s.created_by, '-') if s.created_by else '-'
            })

        for s in pyunit_tasks:
            merged.append({
                'test_id': s.script_id,
                'test_name': s.name,
                'status': s.status,
                'progress': 0,
                'created_at': s.created_at.isoformat() if s.created_at else None,
                'task_type': 'Pytest',
                'created_by': s.created_by or '-',
                'created_by_name': user_map.get(s.created_by, '-') if s.created_by else '-'
            })

        merged.sort(key=lambda x: x['created_at'] or '', reverse=True)
        start = (page - 1) * page_size
        paged = merged[start:start + page_size]
        return paged, total
    except Exception:
        return [], 0