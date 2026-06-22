from flask import Blueprint, request, jsonify
import os
import sys

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from models import db, AiResponseLog

log_bp = Blueprint('log', __name__)


@log_bp.route('/ai-response', methods=['GET'])
def list_ai_response_logs():
    try:
        page = request.args.get('page', 1, type=int)
        per_page = request.args.get('per_page', 10, type=int)
        platform = request.args.get('platform', '').strip()
        req_type = request.args.get('req_type', '').strip()
        status = request.args.get('status', '').strip()
        template_name = request.args.get('template_name', '').strip()
        script_name = request.args.get('script_name', '').strip()
        created_at_start = request.args.get('created_at_start', '').strip()
        created_at_end = request.args.get('created_at_end', '').strip()

        query = AiResponseLog.query
        if platform:
            query = query.filter(AiResponseLog.platform == platform)
        if req_type:
            query = query.filter(AiResponseLog.req_type == req_type)
        if status:
            query = query.filter(AiResponseLog.status == status)
        if template_name:
            query = query.filter(AiResponseLog.template_name.like(f'%{template_name}%'))
        if script_name:
            query = query.filter(AiResponseLog.script_name.like(f'%{script_name}%'))
        if created_at_start:
            query = query.filter(AiResponseLog.created_at >= created_at_start)
        if created_at_end:
            query = query.filter(AiResponseLog.created_at <= created_at_end + ' 23:59:59')

        pagination = query.order_by(AiResponseLog.id.desc()).paginate(
            page=page, per_page=per_page, error_out=False)

        logs = []
        for log in pagination.items:
            logs.append({
                'id': log.id,
                'platform': log.platform,
                'req_type': log.req_type,
                'req_id': log.req_id,
                'model': log.model,
                'duration_ms': log.duration_ms,
                'created_by': log.created_by,
                'template_name': log.template_name,
                'script_name': log.script_name,
                'status': log.status,
                'error_message': log.error_message,
                'created_at': log.created_at.isoformat() if log.created_at else None,
            })

        return jsonify({
            'success': True,
            'logs': logs,
            'total': pagination.total,
            'pages': pagination.pages,
            'page': page
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@log_bp.route('/ai-response/<int:log_id>', methods=['GET'])
def get_ai_response_log(log_id):
    try:
        log = AiResponseLog.query.get(log_id)
        if not log:
            return jsonify({'success': False, 'error': '日志不存在'}), 404

        resp_text = None
        if log.resp_content:
            try:
                resp_text = log.resp_content.decode('utf-8')
            except Exception:
                resp_text = str(log.resp_content)

        return jsonify({
            'success': True,
            'log': {
                'id': log.id,
                'platform': log.platform,
                'req_type': log.req_type,
                'req_id': log.req_id,
                'req_prompt': log.req_prompt,
                'resp_content': resp_text,
                'model': log.model,
                'duration_ms': log.duration_ms,
                'created_by': log.created_by,
                'template_name': log.template_name,
                'script_name': log.script_name,
                'status': log.status,
                'error_message': log.error_message,
                'created_at': log.created_at.isoformat() if log.created_at else None,
            }
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@log_bp.route('/ai-response/<int:log_id>', methods=['DELETE'])
def delete_ai_response_log(log_id):
    try:
        log = AiResponseLog.query.get(log_id)
        if not log:
            return jsonify({'success': False, 'error': '日志不存在'}), 404

        db.session.delete(log)
        db.session.commit()
        return jsonify({'success': True, 'message': '已删除'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500
