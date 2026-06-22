from flask import Blueprint, jsonify
import os
import sys
from datetime import datetime, timedelta

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from models import TestTask, NmapScan, NmapScanReport, NmapApiReport, NmapTask, User
from config import Config

dashboard_bp = Blueprint('dashboard', __name__)

STALL_THRESHOLD_HOURS = 2


def _is_stalled(task):
    """判断任务是否运行挂起（基于心跳机制：5分钟未收到心跳视为挂起；无心跳则超过2小时视为挂起）"""
    if task.status in ('completed', 'failed'):
        return False
    # 优先使用 last_heartbeat，回退到 start_time / created_at
    heartbeat = task.last_heartbeat if hasattr(task, 'last_heartbeat') and task.last_heartbeat else None
    if heartbeat:
        if isinstance(heartbeat, str):
            try:
                heartbeat = datetime.fromisoformat(heartbeat)
            except:
                heartbeat = None
        if heartbeat:
            return (datetime.utcnow() - heartbeat) > timedelta(minutes=5)
    # 无心跳时，回退到 start_time / created_at 的 2 小时阈值
    start = task.start_time if hasattr(task, 'start_time') and task.start_time else task.created_at
    if not start:
        return False
    if isinstance(start, str):
        try:
            start = datetime.fromisoformat(start)
        except:
            return False
    return (datetime.utcnow() - start) > timedelta(hours=STALL_THRESHOLD_HOURS)


def _count_by_type(model, exclude_status=None):
    try:
        query = model.query
        if exclude_status:
            if isinstance(exclude_status, list):
                query = query.filter(~model.status.in_(exclude_status))
            else:
                query = query.filter(model.status != exclude_status)
        total = query.count()
        completed = query.filter(model.status == 'completed').count()
        failed = query.filter(model.status == 'failed').count()
        
        # 统计所有非完成/失败的任务
        running_count = 0
        stalled_count = 0
        
        active_tasks = query.filter(~model.status.in_(['completed', 'failed'])).all()
        for task in active_tasks:
            if _is_stalled(task):
                stalled_count += 1
            elif task.status in ('running', 'analyzing', 'reporting', 'validating'):
                running_count += 1
                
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
    """按数据库中已完成的测试数统计报告"""
    try:
        jmeter_done = TestTask.query.filter(TestTask.status == 'completed').count()
        nmap_done = NmapTask.query.filter(NmapTask.status == 'completed').count()
        nmap_api_done = NmapApiReport.query.filter(NmapApiReport.status == 'completed').count()
        nmap_scan_done = NmapScanReport.query.filter(NmapScanReport.status == 'completed').count()
        return jmeter_done + nmap_done + nmap_api_done + nmap_scan_done
    except Exception:
        return 0


@dashboard_bp.route('/stats', methods=['GET'])
def get_stats():
    try:
        jmeter = _count_by_type(TestTask)
        nmap = _count_by_type(NmapTask)

        # 补充 NMAP-API 报告统计数据
        nmap_api_completed = NmapApiReport.query.filter(NmapApiReport.status == 'completed').count()
        nmap_api_failed = NmapApiReport.query.filter(NmapApiReport.status == 'failed').count()
        nmap_api_total = nmap_api_completed + nmap_api_failed

        # 补充 Nmap 扫描报告统计数据
        nmap_scan_completed = NmapScanReport.query.filter(NmapScanReport.status == 'completed').count()
        nmap_scan_failed = NmapScanReport.query.filter(NmapScanReport.status == 'failed').count()
        nmap_scan_total = nmap_scan_completed + nmap_scan_failed

        # 合并 Nmap 统计数据（扫描脚本执行 + 扫描报告 + API 报告）
        nmap['total'] += nmap_api_total + nmap_scan_total
        nmap['completed'] += nmap_api_completed + nmap_scan_completed
        nmap['failed'] += nmap_api_failed + nmap_scan_failed

        reports = _count_reports()

        total_merged = {
            'total': jmeter['total'] + nmap['total'],
            'completed': jmeter['completed'] + nmap['completed'],
            'failed': jmeter['failed'] + nmap['failed'],
            'running': jmeter['running'] + nmap['running'],
            'stalled': jmeter['stalled'] + nmap['stalled']
        }

        return jsonify({
            'success': True,
            'jmeter': jmeter,
            'nmap': nmap,
            'total': total_merged,
            'reports': reports
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


def _get_task_list():
    """获取合并的任务列表，并标记挂起状态"""
    try:
        from models import db
        # 获取 JMeter 任务
        jmeter_tasks = TestTask.query.order_by(TestTask.created_at.desc()).limit(8).all()
        # 获取 Nmap 任务
        nmap_tasks = NmapTask.query.order_by(NmapTask.created_at.desc()).limit(8).all()
        # 查询用户映射
        user_ids = set()
        for t in jmeter_tasks:
            if t.created_by:
                user_ids.add(t.created_by)
        for s in nmap_tasks:
            if s.created_by:
                user_ids.add(s.created_by)
        user_map = {}
        if user_ids:
            for u in User.query.filter(User.id.in_(list(user_ids))).all():
                user_map[u.id] = u.username
        
        merged = []
        for t in jmeter_tasks:
            status = 'stalled' if _is_stalled(t) else t.status
            merged.append({
                'test_id': t.task_id,
                'test_name': t.task_name,
                'status': status,
                'progress': t.progress,
                'created_at': t.created_at.isoformat() if t.created_at else None,
                'task_type': 'jmeter',
                'created_by': t.created_by or '-',
                'created_by_name': user_map.get(t.created_by, '-') if t.created_by else '-'
            })
            
        for s in nmap_tasks:
            status = 'stalled' if _is_stalled(s) else s.status
            merged.append({
                'test_id': s.task_id,
                'test_name': s.task_name,
                'status': status,
                'progress': 0,
                'created_at': s.created_at.isoformat() if s.created_at else None,
                'task_type': 'nmap',
                'created_by': s.created_by or '-',
                'created_by_name': user_map.get(s.created_by, '-') if s.created_by else '-'
            })
            
        merged.sort(key=lambda x: x['created_at'] or '', reverse=True)
        return merged[:8]
    except Exception:
        return []
