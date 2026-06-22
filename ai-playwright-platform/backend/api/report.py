
from flask import Blueprint, request, jsonify, send_file, Response
import os
import sys
import csv
import io
from datetime import datetime

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from models import db, PlaywrightScript, PytestScript, PlaywrightTask, PytestTask, User

report_bp = Blueprint('report', __name__)

@report_bp.route('/list', methods=['GET'])
def list_reports():
    """获取报告列表（Playwright + Pytest 执行记录）"""
    try:
        user_map = {}
        for u in User.query.all():
            user_map[u.id] = u.username

        reports = []

        for t in PlaywrightTask.query.filter(
            PlaywrightTask.status.in_(['completed', 'failed', 'error', 'timeout', 'stopped'])
        ).order_by(PlaywrightTask.created_at.desc()).limit(100).all():
            reports.append({
                'id': t.task_id, 'name': t.task_name, 'type': 'playwright',
                'status': t.status,
                'created_by_name': user_map.get(t.created_by, '-') if t.created_by else '-',
                'created_at': t.created_at.isoformat() if t.created_at else None
            })

        for t in PytestTask.query.filter(
            PytestTask.status.in_(['completed', 'failed', 'error', 'timeout', 'stopped'])
        ).order_by(PytestTask.created_at.desc()).limit(100).all():
            reports.append({
                'id': t.task_id, 'name': t.task_name, 'type': 'pytest',
                'status': t.status,
                'created_by_name': user_map.get(t.created_by, '-') if t.created_by else '-',
                'created_at': t.created_at.isoformat() if t.created_at else None
            })

        reports.sort(key=lambda x: x.get('created_at', ''), reverse=True)
        return jsonify({'success': True, 'reports': reports})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@report_bp.route('/view/<report_id>', methods=['GET'])
def view_report(report_id):
    """查看生成的HTML报告"""
    try:
        t = PlaywrightTask.query.filter_by(task_id=report_id).first()
        if t and t.result_path and os.path.exists(t.result_path):
            with open(t.result_path, 'r', encoding='utf-8') as f:
                return jsonify({'success': True, 'content': f.read()[:500000], 'type': 'playwright'})
        if t:
            return jsonify({'success': True, 'content': (t.last_result or '')[:500000], 'type': 'playwright'})

        t = PytestTask.query.filter_by(task_id=report_id).first()
        if t and t.result_path and os.path.exists(t.result_path):
            with open(t.result_path, 'r', encoding='utf-8') as f:
                return jsonify({'success': True, 'content': f.read()[:500000], 'type': 'pytest'})
        if t:
            s = PytestScript.query.filter_by(script_id=t.script_id).first()
            if s and s.script_path and os.path.exists(s.script_path):
                with open(s.script_path, 'r', encoding='utf-8') as f:
                    return jsonify({'success': True, 'content': f.read()[:500000], 'type': 'pytest'})
        return jsonify({'success': False, 'error': '报告不存在'}), 404
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@report_bp.route('/download/<report_id>', methods=['GET'])
def download_report(report_id):
    """下载生成的HTML报告"""
    try:
        t = PlaywrightTask.query.filter_by(task_id=report_id).first()
        if t and t.result_path and os.path.exists(t.result_path):
            return send_file(t.result_path, as_attachment=True, download_name=f"{t.task_name}_report.html")

        t = PytestTask.query.filter_by(task_id=report_id).first()
        if t and t.result_path and os.path.exists(t.result_path):
            return send_file(t.result_path, as_attachment=True, download_name=f"{t.task_name}_report.html")
        return jsonify({'success': False, 'error': '报告文件不存在'}), 404
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@report_bp.route('/download/csv/<report_id>', methods=['GET'])
def download_csv(report_id):
    """导出CSV测试结果"""
    try:
        t = PlaywrightTask.query.filter_by(task_id=report_id).first()
        if t:
            output = io.StringIO()
            writer = csv.writer(output)
            writer.writerow(['Task', 'Status', 'Duration', 'Browser'])
            writer.writerow([t.task_name, t.status, t.duration or 0, t.browser or ''])
            return Response(output.getvalue(), mimetype='text/csv',
                          headers={'Content-Disposition': f'attachment;filename={t.task_name}_report.csv'})
        t = PytestTask.query.filter_by(task_id=report_id).first()
        if t:
            output = io.StringIO()
            writer = csv.writer(output)
            writer.writerow(['Task', 'Status', 'Duration', 'Args'])
            writer.writerow([t.task_name, t.status, t.duration or 0, t.pytest_args or ''])
            return Response(output.getvalue(), mimetype='text/csv',
                          headers={'Content-Disposition': f'attachment;filename={t.task_name}_report.csv'})
        return jsonify({'success': False, 'error': '报告不存在'}), 404
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@report_bp.route('/delete/<report_id>', methods=['DELETE'])
def delete_report(report_id):
    """删除报告"""
    try:
        t = PlaywrightTask.query.filter_by(task_id=report_id).first()
        if t:
            db.session.delete(t)
            db.session.commit()
            return jsonify({'success': True, 'message': '已删除'})

        t = PytestTask.query.filter_by(task_id=report_id).first()
        if t:
            db.session.delete(t)
            db.session.commit()
            return jsonify({'success': True, 'message': '已删除'})

        return jsonify({'success': False, 'error': '报告不存在'}), 404
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500
