"""
Portal SSO 统一认证适配层

接收 Portal 签发的 JWT Token（SHARED_JWT_SECRET 签名），
验证通过后返回本平台 Simple JWT Token，实现单点登录。

用法：
  前端拿到 Portal Token → POST /api/sso-login/ { token: "<portal_jwt>" }
  → 返回 { status: "success", data: { access, refresh, user } }
"""
import os
import jwt

from django.contrib.auth import get_user_model
from django.views.decorators.csrf import csrf_exempt
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework_simplejwt.tokens import RefreshToken

User = get_user_model()

SHARED_JWT_SECRET = os.environ.get("SHARED_JWT_SECRET", "")
JWT_SECRET_MIN_LENGTH = 16


def verify_portal_token(portal_token: str):
    """
    用 SHARED_JWT_SECRET 验证 Portal 签发的 JWT。
    返回 payload dict，验证失败返回 None。
    """
    if not SHARED_JWT_SECRET or len(SHARED_JWT_SECRET) < JWT_SECRET_MIN_LENGTH:
        return None
    try:
        return jwt.decode(portal_token, SHARED_JWT_SECRET, algorithms=["HS256"])
    except (jwt.ExpiredSignatureError, jwt.InvalidTokenError):
        return None


def get_or_create_user_from_portal(payload: dict):
    """
    从 Portal JWT payload 获取或创建本地用户。
    payload 中至少需要 username 字段。
    首次访问自动创建，角色从 payload.role 同步。
    """
    username = payload.get("username")
    if not username:
        return None

    user, created = User.objects.get_or_create(
        username=username,
        defaults={
            "email": payload.get("email", ""),
            "first_name": payload.get("first_name", ""),
            "last_name": payload.get("last_name", ""),
            "is_active": True,
        },
    )

    if created:
        print(f"[SSO] 首次访问自动创建本地用户: {username}")
    else:
        # 同步 Portal 端的基本信息
        updated = False
        email = payload.get("email", "")
        if email and user.email != email:
            user.email = email
            updated = True
        first_name = payload.get("first_name", "")
        if first_name and user.first_name != first_name:
            user.first_name = first_name
            updated = True
        last_name = payload.get("last_name", "")
        if last_name and user.last_name != last_name:
            user.last_name = last_name
            updated = True
        if updated:
            user.save()
            print(f"[SSO] 同步用户信息: {username}")

    # 同步 is_active 状态
    if not user.is_active and payload.get("is_active", True):
        user.is_active = True
        user.save()

    return user


def build_local_jwt(user):
    """为本平台用户签发 Simple JWT（含 access + refresh）"""
    refresh = RefreshToken.for_user(user)
    return {
        "access": str(refresh.access_token),
        "refresh": str(refresh),
        "user": {
            "id": user.id,
            "username": user.username,
            "email": user.email,
            "first_name": user.first_name,
            "last_name": user.last_name,
            "is_staff": user.is_staff,
            "is_active": user.is_active,
        },
    }


@csrf_exempt
@api_view(["POST"])
@permission_classes([AllowAny])
def sso_login(request):
    """
    SSO 单点登录入口

    请求: { "token": "<portal_jwt>" }
    成功: { "code": 200, "msg": "SSO 登录成功", "data": { "access": "...", "refresh": "...", "user": {...} } }
    失败: { "code": 401, "msg": "...", "data": null }
    """
    data = request.data
    portal_token = (data or {}).get("token", "").strip()

    if not portal_token:
        return Response({"detail": "Token 不能为空"}, status=400)

    payload = verify_portal_token(portal_token)
    if not payload:
        return Response({"detail": "Token 无效或已过期"}, status=401)

    user = get_or_create_user_from_portal(payload)
    if not user:
        return Response({"detail": "Token 中缺少用户信息"}, status=401)

    if not user.is_active:
        return Response({"detail": "账户已被禁用"}, status=403)

    local_token = build_local_jwt(user)

    return Response({
        "status": "success",
        "code": 200,
        "message": "SSO 登录成功",
        "data": local_token,
    })
