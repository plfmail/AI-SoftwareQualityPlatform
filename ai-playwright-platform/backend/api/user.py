"""
用户管理模块 - 用户 CRUD、角色权限管理
仅 system_admin 可访问
"""
from flask import Blueprint, request, jsonify, g
from models import db, User, Role, Permission, RolePermission, UserLog
from api.auth import admin_required, login_required, log_user_action, PORTAL_API_URL
import bcrypt
import requests
import os

user_bp = Blueprint('user', __name__)


@user_bp.route('/list', methods=['GET'])
@admin_required
def list_users():
    """分页查询用户列表"""
    page = request.args.get('page', 1, type=int)
    page_size = min(request.args.get('page_size', 20, type=int), 100)
    keyword = request.args.get('keyword', '').strip()
    role = request.args.get('role', '').strip()
    status = request.args.get('status', '').strip()
    
    query = User.query
    if keyword:
        query = query.filter(
            db.or_(
                User.username.like(f'%{keyword}%'),
                User.email.like(f'%{keyword}%')
            )
        )
    if role:
        query = query.filter(User.role == role)
    if status:
        query = query.filter(User.status == (status == 'enabled'))
    
    total = query.count()
    users = query.order_by(User.created_at.desc()).offset((page - 1) * page_size).limit(page_size).all()
    
    # 预加载角色映射
    roles = {r.role_code: r.role_name for r in Role.query.all()}
    
    return jsonify({
        'code': 200,
        'msg': 'success',
        'data': {
            'list': [{
                'id': u.id,
                'username': u.username,
                'email': u.email,
                'phone': u.phone,
                'department': u.department,
                'role': u.role,
                'role_name': roles.get(u.role, u.role),
                'status': u.status,
                'description': u.description,
                'last_login_at': u.last_login_at.isoformat() if u.last_login_at else None,
                'created_at': u.created_at.isoformat() if u.created_at else None
            } for u in users],
            'total': total,
            'page': page,
            'page_size': page_size
        }
    })


@user_bp.route('/<int:user_id>', methods=['GET'])
@admin_required
def get_user(user_id):
    """获取单个用户详情"""
    user = User.query.get(user_id)
    if not user:
        return jsonify({'code': 404, 'msg': '用户不存在', 'data': None}), 404
    
    role_obj = Role.query.filter_by(role_code=user.role).first()
    role_name = role_obj.role_name if role_obj else user.role
    
    return jsonify({
        'code': 200,
        'msg': 'success',
        'data': {
            'id': user.id,
            'username': user.username,
            'email': user.email,
            'phone': user.phone,
            'department': user.department,
            'role': user.role,
            'role_name': role_name,
            'status': user.status,
            'description': user.description,
            'last_login_at': user.last_login_at.isoformat() if user.last_login_at else None,
            'created_at': user.created_at.isoformat() if user.created_at else None
        }
    })


@user_bp.route('', methods=['POST'])
@admin_required
def create_user():
    """
    创建新用户。
    流程：先在 Portal auth.users 创建全局唯一账号（防止跨平台重名），
    再在本地 users 表创建平台专属用户信息。
    """
    data = request.get_json() or {}
    username = data.get('username', '').strip()
    password = data.get('password', '')
    email = data.get('email', '').strip()
    phone = data.get('phone', '').strip()
    department = data.get('department', '').strip()
    role = data.get('role', 'test_engineer').strip()
    description = data.get('description', '').strip()

    if not username or not password:
        return jsonify({'code': 400, 'msg': '用户名和密码不能为空', 'data': None}), 400

    if len(password) < 8:
        return jsonify({'code': 400, 'msg': '密码至少8位', 'data': None}), 400

    # 检查本地用户名唯一
    if User.query.filter_by(username=username).first():
        return jsonify({'code': 400, 'msg': '用户名已存在', 'data': None}), 400

    # 【关键】先在 Portal auth.users 创建全局账号（防止子平台重名）
    def _portal_create_user():
        internal_key = os.environ.get('INTERNAL_API_KEY', '')
        headers = {"Content-Type": "application/json"}
        if internal_key:
            headers['X-Internal-Key'] = internal_key
        portal_resp = requests.post(
            f"{PORTAL_API_URL}/api/users",
            json={"username": username, "password": password, "role": role},
            timeout=10,
            headers=headers
        )
        portal_data = portal_resp.json()
        if not portal_resp.ok or not portal_data.get('success'):
            return False, portal_data.get('message', '')
        return True, portal_data

    ok, msg = False, ''
    try:
        ok, msg = _portal_create_user()
        if not ok:
            # Portal 用户残留, 先删除再重试
            try:
                requests.delete(f"{PORTAL_API_URL}/api/users/{username}", timeout=10)
                print(f"[INFO] Portal 用户 {username} 已清理，重试创建")
                ok, msg = _portal_create_user()
            except Exception:
                pass
        if not ok:
            return jsonify({'code': 409, 'msg': f'用户名已被注册: {msg}', 'data': None}), 409
    except Exception as e:
        print(f"[WARN] Failed to create user in Portal: {e}")
        return jsonify({'code': 503, 'msg': '无法连接统一认证服务，请稍后重试', 'data': None}), 503

    # 检查角色有效性（如 roles 表为空则初始化默认角色）
    role_obj = Role.query.filter_by(role_code=role).first()
    if not role_obj:
        from api.auth import _init_default_roles
        _init_default_roles()
        role_obj = Role.query.filter_by(role_code=role).first()
    if not role_obj:
        return jsonify({'code': 400, 'msg': '无效的角色代码', 'data': None}), 400

    hashed = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
    user = User(
        username=username,
        password_hash=hashed,
        email=email,
        phone=phone,
        department=department,
        role=role,
        description=description,
        status=True
    )
    from sqlalchemy.exc import IntegrityError
    from sqlalchemy import text
    try:
        db.session.add(user)
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        # 强制关闭当前 session，下次查询获取新连接（绕过触发器未提交的事务缓存）
        db.session.remove()
        existing = db.session.query(User).filter(
            text("username = :username")
        ).params(username=username).first()
        if existing:
            print(f"[WARN] 用户 {username} 已通过触发器同步，跳过本地创建")
            log_user_action(g.current_user, 'create_user', target_type='user', target_id=existing.id,
                            detail=f'创建用户（触发器同步）: {username}, 角色: {role}', ip=request.remote_addr)
            return jsonify({
                'code': 201,
                'msg': '用户创建成功',
                'data': {'id': existing.id, 'username': existing.username}
            }), 201
        else:
            # 触发器也未同步，属于未知异常，清理 Portal 后重抛
            try:
                requests.delete(f"{PORTAL_API_URL}/api/users/{username}", timeout=10)
            except Exception:
                pass
            raise

    log_user_action(g.current_user, 'create_user', target_type='user', target_id=user.id,
                    detail=f'创建用户: {username}, 角色: {role}', ip=request.remote_addr)

    return jsonify({
        'code': 201,
        'msg': '用户创建成功',
        'data': {'id': user.id, 'username': user.username}
    }), 201


@user_bp.route('/<int:user_id>', methods=['PUT'])
@admin_required
def update_user(user_id):
    """修改用户信息（姓名、邮箱、部门等，不含密码和角色）"""
    user = User.query.get(user_id)
    if not user:
        return jsonify({'code': 404, 'msg': '用户不存在', 'data': None}), 404
    
    data = request.get_json() or {}
    
    if 'email' in data:
        user.email = data['email'].strip()
    if 'phone' in data:
        user.phone = data['phone'].strip()
    if 'department' in data:
        user.department = data['department'].strip()
    if 'description' in data:
        user.description = data['description'].strip()
    
    db.session.commit()
    
    log_user_action(g.current_user, 'update_user', target_type='user', target_id=user.id,
                    detail=f'更新用户信息: {user.username}', ip=request.remote_addr)
    
    return jsonify({'code': 200, 'msg': '用户信息更新成功', 'data': {'id': user.id}})


@user_bp.route('/<int:user_id>/password', methods=['PUT'])
@admin_required
def reset_password(user_id):
    """管理员重置用户密码"""
    user = User.query.get(user_id)
    if not user:
        return jsonify({'code': 404, 'msg': '用户不存在', 'data': None}), 404
    
    data = request.get_json() or {}
    new_password = data.get('password', '')
    
    if len(new_password) < 8:
        return jsonify({'code': 400, 'msg': '密码至少8位', 'data': None}), 400
    
    hashed = bcrypt.hashpw(new_password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
    user.password_hash = hashed
    db.session.commit()

    # 同步 Portal 密码
    try:
        requests.put(
            f"{PORTAL_API_URL}/api/users/{user.username}/password",
            json={"password": new_password},
            timeout=10,
            headers={"Content-Type": "application/json", "X-Internal-Key": os.environ.get('INTERNAL_API_KEY', '')}
        )
    except Exception as e:
        print(f"[WARN] Portal password sync failed: {e}")

    log_user_action(g.current_user, 'reset_password', target_type='user', target_id=user.id,
                    detail=f'重置密码: {user.username}', ip=request.remote_addr)
    
    return jsonify({'code': 200, 'msg': '密码重置成功', 'data': None})


@user_bp.route('/<int:user_id>/role', methods=['PUT'])
@admin_required
def change_role(user_id):
    """修改用户角色"""
    user = User.query.get(user_id)
    if not user:
        return jsonify({'code': 404, 'msg': '用户不存在', 'data': None}), 404
    
    # 不允许修改自己的角色
    if user.id == g.current_user.id:
        return jsonify({'code': 403, 'msg': '不能修改自己的角色', 'data': None}), 403
    
    data = request.get_json() or {}
    new_role = data.get('role', '').strip()
    
    role_obj = Role.query.filter_by(role_code=new_role).first()
    if not role_obj:
        return jsonify({'code': 400, 'msg': '无效的角色代码', 'data': None}), 400
    
    old_role = user.role
    user.role = new_role
    db.session.commit()

    # 同步 Portal 角色
    try:
        requests.put(
            f"{PORTAL_API_URL}/api/users/{user.username}/role",
            json={"role": new_role},
            timeout=10,
            headers={"Content-Type": "application/json", "X-Internal-Key": os.environ.get('INTERNAL_API_KEY', '')}
        )
    except Exception as e:
        print(f"[WARN] Portal role sync failed: {e}")

    log_user_action(g.current_user, 'change_role', target_type='user', target_id=user.id,
                    detail=f'角色变更: {user.username} {old_role} -> {new_role}', ip=request.remote_addr)
    
    return jsonify({'code': 200, 'msg': '角色修改成功', 'data': {'role': new_role}})


@user_bp.route('/<int:user_id>/status', methods=['PUT'])
@admin_required
def toggle_status(user_id):
    """启用/禁用账户"""
    user = User.query.get(user_id)
    if not user:
        return jsonify({'code': 404, 'msg': '用户不存在', 'data': None}), 404
    
    # 不允许禁用自己
    if user.id == g.current_user.id:
        return jsonify({'code': 403, 'msg': '不能禁用自己', 'data': None}), 403
    
    data = request.get_json() or {}
    new_status = data.get('status', True)
    user.status = new_status
    db.session.commit()
    
    action_str = 'enable' if new_status else 'disable'
    log_user_action(g.current_user, action_str, target_type='user', target_id=user.id,
                    detail=f'{"启用" if new_status else "禁用"}账户: {user.username}', ip=request.remote_addr)
    
    return jsonify({'code': 200, 'msg': f'账户已{"启用" if new_status else "禁用"}', 'data': {'status': new_status}})


@user_bp.route('/<int:user_id>', methods=['DELETE'])
@admin_required
def delete_user(user_id):
    """删除用户（真删除）"""
    user = User.query.get(user_id)
    if not user:
        return jsonify({'code': 404, 'msg': '用户不存在', 'data': None}), 404

    if user.id == g.current_user.id:
        return jsonify({'code': 403, 'msg': '不能删除自己', 'data': None}), 403

    username = user.username

    # 同步删除 Portal 认证账号（如已删除则忽略）
    try:
        internal_key = os.environ.get('INTERNAL_API_KEY', '')
        headers = {"Content-Type": "application/json"}
        if internal_key:
            headers['X-Internal-Key'] = internal_key
        portal_resp = requests.delete(f"{PORTAL_API_URL}/api/users/{username}", timeout=10, headers=headers)
        if portal_resp.status_code == 404:
            print(f"[INFO] Portal 用户 {username} 已不存在，跳过同步删除")
        elif not portal_resp.ok:
            portal_data = portal_resp.json()
            return jsonify({'code': 500, 'msg': f'删除统一认证账号失败: {portal_data.get("message", portal_resp.text)}', 'data': None}), 500
    except Exception as e:
        return jsonify({'code': 503, 'msg': f'无法连接统一认证服务: {e}', 'data': None}), 503

    db.session.delete(user)
    db.session.commit()

    log_user_action(g.current_user, 'delete_user', target_type='user', target_id=user_id,
                    detail=f'删除用户: {username}', ip=request.remote_addr)

    return jsonify({'code': 200, 'msg': '用户已删除', 'data': None})


# ============================================================
# 角色与权限管理
# ============================================================

@user_bp.route('/roles', methods=['GET'])
@login_required
def list_roles():
    """获取所有角色列表"""
    roles = Role.query.filter_by(is_active=True).all()
    return jsonify({
        'code': 200,
        'msg': 'success',
        'data': [r.to_dict() for r in roles]
    })


@user_bp.route('/roles/<int:role_id>/permissions', methods=['GET'])
@admin_required
def get_role_permissions_list(role_id):
    """获取某角色的所有权限"""
    role = Role.query.get(role_id)
    if not role:
        return jsonify({'code': 404, 'msg': '角色不存在', 'data': None}), 404
    
    perms = db.session.query(Permission).join(
        RolePermission, Permission.id == RolePermission.permission_id
    ).filter(RolePermission.role_id == role_id).all()
    
    return jsonify({
        'code': 200,
        'msg': 'success',
        'data': [p.to_dict() for p in perms]
    })


@user_bp.route('/permissions', methods=['GET'])
@admin_required
def list_permissions():
    """获取所有权限定义"""
    perms = Permission.query.all()
    return jsonify({
        'code': 200,
        'msg': 'success',
        'data': [p.to_dict() for p in perms]
    })
