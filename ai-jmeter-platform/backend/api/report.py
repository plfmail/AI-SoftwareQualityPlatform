
from flask import Blueprint, request, jsonify, send_file
import os
import sys

MAX_REPORT_PREVIEW_SIZE = 5 * 1024 * 1024

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config import Config

report_bp = Blueprint('report', __name__)

def _resolve_report(report_id):
    """根据 ID 查找报告，返回 (type, record) 或 (None, None)"""
    from models import TestReport, NmapScanReport, NmapApiReport
    r = TestReport.query.filter_by(task_id=report_id).first()
    if r:
        return 'jmeter', r
    r = NmapScanReport.query.filter_by(report_id=report_id).first()
    if r:
        return 'nmap_scan', r
    r = NmapApiReport.query.filter_by(report_id=report_id).first()
    if r:
        return 'nmap_api', r
    return None, None

@report_bp.route('/list', methods=['GET'])
def list_reports():
    try:
        from models import TestReport, NmapScanReport, NmapApiReport, User
        report_type = request.args.get('type', '')
        page = int(request.args.get('page', 1))
        page_size = int(request.args.get('page_size', 50))

        user_map = {}
        for u in User.query.all():
            user_map[u.id] = u.username

        all_reports = []

        if not report_type or report_type == 'jmeter':
            q = TestReport.query
            for r in q.order_by(TestReport.created_at.desc()).offset((page - 1) * page_size).limit(page_size).all():
                d = r.to_dict()
                d['_type'] = 'jmeter'
                d['created_by_name'] = user_map.get(r.created_by, '-')
                d['task_name'] = d.get('task_name', '')
                all_reports.append(d)

        if not report_type or report_type == 'nmap_scan':
            for r in NmapScanReport.query.order_by(NmapScanReport.created_at.desc()).limit(page_size).all():
                d = r.to_dict()
                d['_type'] = 'nmap_scan'
                d['created_by_name'] = user_map.get(r.created_by, '-')
                d['task_name'] = d.get('scan_name', '') or d.get('target', '')
                all_reports.append(d)

        if not report_type or report_type == 'nmap_api':
            for r in NmapApiReport.query.order_by(NmapApiReport.created_at.desc()).limit(page_size).all():
                d = r.to_dict()
                d['_type'] = 'nmap_api'
                d['created_by_name'] = user_map.get(r.created_by, '-')
                d['task_name'] = d.get('target', '')
                all_reports.append(d)

        all_reports.sort(key=lambda x: x.get('created_at', ''), reverse=True)
        return jsonify({'success': True, 'reports': all_reports[:page_size], 'total': len(all_reports)})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@report_bp.route('/view/<report_id>', methods=['GET'])
def view_report(report_id):
    try:
        rtype, record = _resolve_report(report_id)
        if not record:
            return jsonify({'success': False, 'error': '报告不存在'}), 404

        if rtype == 'jmeter':
            fp = record.file_path or os.path.join(Config.REPORT_DIR, f"{record.task_id}_report.html")
            if not os.path.exists(fp):
                return jsonify({'success': False, 'error': '报告文件不存在'}), 404
            # JMeter -e -o 生成的是目录，实际文件在 index.html 中
            if os.path.isdir(fp):
                fp = os.path.join(fp, 'index.html')
                if not os.path.exists(fp):
                    return jsonify({'success': False, 'error': '报告文件不存在'}), 404
            file_size = os.path.getsize(fp)
            truncated = file_size > MAX_REPORT_PREVIEW_SIZE
            with open(fp, 'r', encoding='utf-8') as f:
                if truncated:
                    content = f.read(MAX_REPORT_PREVIEW_SIZE)
                    for cut_tag in ['</table>', '</div>', '</body>']:
                        last_idx = content.rfind(cut_tag)
                        if last_idx != -1:
                            content = content[:last_idx + len(cut_tag)]
                            break
                    content += (
                        f'\n<!-- [预览已截断，原文件 {file_size / 1024 / 1024:.1f} MB，'
                        f'请使用报告下载功能查看完整内容] -->'
                    )
                else:
                    content = f.read()
            return jsonify({
                'success': True, 'test_id': report_id, 'content': content,
                'truncated': truncated, 'original_size': file_size
            })

        elif rtype == 'nmap_scan':
            content = record.ai_analysis or ''
            # 如果有文件路径且 ai_analysis 为空，尝试读文件
            if not content and record.file_path and os.path.exists(record.file_path):
                with open(record.file_path, 'r', encoding='utf-8') as f:
                    content = f.read()
            return jsonify({
                'success': True, 'test_id': report_id, 'content': content,
                'truncated': False, 'original_size': len(content)
            })

        else:  # nmap_api
            content = record.content or ''
            if not content and record.file_path and os.path.exists(record.file_path):
                with open(record.file_path, 'r', encoding='utf-8') as f:
                    content = f.read()
            return jsonify({
                'success': True, 'test_id': report_id, 'content': content,
                'truncated': False, 'original_size': len(content)
            })

    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@report_bp.route('/download/<report_id>', methods=['GET'])
def download_report(report_id):
    try:
        rtype, record = _resolve_report(report_id)
        if not record:
            return jsonify({'success': False, 'error': '报告不存在'}), 404

        if rtype == 'jmeter':
            fp = record.file_path or os.path.join(Config.REPORT_DIR, f"{record.task_id}_report.html")
            # JMeter -e -o 生成的是目录，取 index.html
            if os.path.isdir(fp):
                fp = os.path.join(fp, 'index.html')
            fname = f"{record.task_name or record.task_id}_report.html"
        else:
            fp = record.file_path
            fname = record.file_name or f"{record.report_id}.html"

        if not fp or not os.path.exists(fp):
            return jsonify({'success': False, 'error': '报告文件不存在'}), 404

        return send_file(fp, as_attachment=True, download_name=fname)
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@report_bp.route('/download/csv/<report_id>', methods=['GET'])
def download_csv(report_id):
    try:
        rtype, record = _resolve_report(report_id)
        if rtype != 'jmeter':
            return jsonify({'success': False, 'error': '仅 JMeter 报告支持 CSV 下载'}), 400

        base_name = report_id
        csv_file = os.path.join(Config.LOG_DIR, f"{base_name}_result.csv")
        if not os.path.exists(csv_file):
            return jsonify({'success': False, 'error': 'CSV 文件不存在'}), 404

        return send_file(csv_file, mimetype='text/csv', as_attachment=True, download_name=f"{base_name}_result.csv")
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@report_bp.route('/delete/<report_id>', methods=['DELETE'])
def delete_report(report_id):
    try:
        from models import db
        rtype, record = _resolve_report(report_id)
        if not record:
            return jsonify({'success': False, 'error': '报告不存在'}), 404

        deleted = []

        if rtype == 'jmeter':
            # 删除关联文件
            fp = record.file_path
            if fp and os.path.exists(fp):
                if os.path.isdir(fp):
                    import shutil
                    shutil.rmtree(fp, ignore_errors=True)
                else:
                    os.remove(fp)
                deleted.append(fp)
            # 清理 TestTask 记录的 report_file_path
            try:
                from models import TestTask
                task = TestTask.query.filter_by(task_id=record.task_id).first()
                if task:
                    task.report_file_path = None
                    db.session.add(task)
            except:
                pass
        else:
            if record.file_path and os.path.exists(record.file_path):
                os.remove(record.file_path)
                deleted.append(record.file_path)

        db.session.delete(record)
        db.session.commit()
        return jsonify({'success': True, 'message': f'已删除 {len(deleted)} 个文件', 'deleted_files': deleted})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500
