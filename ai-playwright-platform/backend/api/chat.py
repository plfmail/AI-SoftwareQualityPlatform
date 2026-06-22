import os
import sys
import uuid
from flask import Blueprint, request, jsonify, Response, stream_with_context, g
from datetime import datetime

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from models import db, Conversation, ConversationMessage, User
from services.ai_service import AIService
from api.auth import login_required

chat_bp = Blueprint('chat', __name__)


@chat_bp.route('/conversations', methods=['GET'])
@login_required
def list_conversations():
    try:
        service_type = request.args.get('service_type', 'playwright')
        conversations = Conversation.query.filter_by(
            created_by=g.current_user.id if getattr(g, 'current_user', None) else None,
            service_type=service_type
        ).order_by(Conversation.updated_at.desc()).limit(50).all()
        return jsonify({'success': True, 'conversations': [c.to_dict() for c in conversations]})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@chat_bp.route('/conversations', methods=['POST'])
@login_required
def create_conversation():
    try:
        data = request.get_json()
        if data is None or not isinstance(data, dict):
            return jsonify({'success': False, 'error': '请提供请求体'}), 400

        title = (data.get('title') or '').strip()
        service_type = (data.get('service_type') or 'playwright').strip()

        if not title:
            return jsonify({'success': False, 'error': '对话标题不能为空'}), 400
        if service_type not in ('playwright', 'jmeter', 'pytest'):
            return jsonify({'success': False, 'error': '无效的 service_type'}), 400

        conversation_id = str(uuid.uuid4())
        user_id = g.current_user.id if getattr(g, 'current_user', None) else None
        conv = Conversation(
            conversation_id=conversation_id,
            title=title,
            service_type=service_type,
            created_by=user_id
        )
        db.session.add(conv)
        db.session.commit()
        return jsonify({'success': True, 'conversation': conv.to_dict()}), 201
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500


@chat_bp.route('/conversations/<conversation_id>', methods=['DELETE'])
@login_required
def delete_conversation(conversation_id):
    try:
        conv = Conversation.query.filter_by(conversation_id=conversation_id).first()
        if not conv:
            return jsonify({'success': False, 'error': '对话不存在'}), 404
        ConversationMessage.query.filter_by(conversation_id=conversation_id).delete()
        db.session.delete(conv)
        db.session.commit()
        return jsonify({'success': True})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500


@chat_bp.route('/conversations/<conversation_id>/messages', methods=['GET'])
@login_required
def get_messages(conversation_id):
    try:
        messages = ConversationMessage.query.filter_by(
            conversation_id=conversation_id
        ).order_by(ConversationMessage.created_at.asc()).all()
        return jsonify({'success': True, 'messages': [m.to_dict() for m in messages]})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@chat_bp.route('/conversations/<conversation_id>/messages', methods=['POST'])
@login_required
def send_message(conversation_id):
    try:
        data = request.get_json()
        user_content = data.get('content', '')
        stream = data.get('stream', False)

        if not user_content.strip():
            return jsonify({'success': False, 'error': '消息内容不能为空'}), 400

        conv = Conversation.query.filter_by(conversation_id=conversation_id).first()
        if not conv:
            conv = Conversation(
                conversation_id=conversation_id,
                title=user_content[:50],
                service_type=data.get('service_type', 'playwright'),
                created_by=g.current_user.id if getattr(g, 'current_user', None) else None
            )
            db.session.add(conv)
            db.session.flush()

        user_msg = ConversationMessage(
            conversation_id=conversation_id,
            role='user',
            content=user_content
        )
        db.session.add(user_msg)

        history = ConversationMessage.query.filter_by(
            conversation_id=conversation_id
        ).order_by(ConversationMessage.created_at.asc()).all()
        messages = [{'role': m.role, 'content': m.content} for m in history]

        if not conv.title or conv.title == '新对话':
            conv.title = user_content[:50]

        db.session.commit()

        if stream:
            import json

            def generate():
                ai_service = AIService.create()
                full_content = ''
                try:
                    for chunk in ai_service.chat_stream(messages):
                        full_content += chunk
                        yield f"data: {json.dumps({'chunk': chunk}, ensure_ascii=False)}\n\n"
                except Exception as e:
                    yield f"data: {json.dumps({'error': str(e)}, ensure_ascii=False)}\n\n"
                    return

                ai_msg = ConversationMessage(
                    conversation_id=conversation_id,
                    role='assistant',
                    content=full_content,
                    model_used=ai_service.get_config_from_db().get('model', 'unknown')
                )
                db.session.add(ai_msg)
                db.session.commit()

                yield f"data: {json.dumps({'done': True, 'message': ai_msg.to_dict()}, ensure_ascii=False)}\n\n"

            return Response(
                stream_with_context(generate()),
                mimetype='text/event-stream',
                headers={'Cache-Control': 'no-cache', 'X-Accel-Buffering': 'no'}
            )

        ai_service = AIService.create()
        reply = ai_service.chat(messages)

        ai_msg = ConversationMessage(
            conversation_id=conversation_id,
            role='assistant',
            content=reply,
            model_used=ai_service.get_config_from_db().get('model', 'unknown')
        )
        db.session.add(ai_msg)
        db.session.commit()

        return jsonify({'success': True, 'message': ai_msg.to_dict()})
    except Exception as e:
        db.session.rollback()
        err_msg = str(e)
        if 'API Key' in err_msg and ('未配置' in err_msg or '无效' in err_msg):
            return jsonify({'success': False, 'error': err_msg}), 503
        return jsonify({'success': False, 'error': err_msg}), 500


@chat_bp.route('/stream', methods=['POST'])
@login_required
def stream_chat():
    try:
        data = request.get_json()
        messages = data.get('messages', [])
        if not messages:
            return jsonify({'success': False, 'error': '消息列表不能为空'}), 400

        import json as _json

        def generate():
            ai_service = AIService.create()
            full_content = ''
            try:
                for chunk in ai_service.chat_stream(messages):
                    full_content += chunk
                    yield f"data: {_json.dumps({'chunk': chunk}, ensure_ascii=False)}\n\n"
            except Exception as e:
                yield f"data: {_json.dumps({'error': str(e)}, ensure_ascii=False)}\n\n"
                return

            yield f"data: {_json.dumps({'done': True, 'model': ai_service.get_config_from_db().get('model', 'unknown')}, ensure_ascii=False)}\n\n"

        return Response(
            stream_with_context(generate()),
            mimetype='text/event-stream',
            headers={'Cache-Control': 'no-cache', 'X-Accel-Buffering': 'no'}
        )
    except Exception as e:
        err_msg = str(e)
        if 'API Key' in err_msg and ('未配置' in err_msg or '无效' in err_msg):
            return jsonify({'success': False, 'error': err_msg}), 503
        return jsonify({'success': False, 'error': err_msg}), 500