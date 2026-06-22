"""
Accounts 模块视图：JWT Token 获取 + 用户注册
"""
from rest_framework import status, viewsets
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework_simplejwt.views import TokenObtainPairView
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError

User = get_user_model()

from .serializers import UserDetailSerializer


class UserViewSet(viewsets.ModelViewSet):
    """用户 CRUD ViewSet（仅系统管理员可访问）"""
    queryset = User.objects.all().order_by('-date_joined')
    serializer_class = UserDetailSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        qs = User.objects.all().order_by('-date_joined')
        search = self.request.query_params.get('search', '')
        if search:
            from django.db.models import Q
            qs = qs.filter(Q(username__icontains=search) | Q(email__icontains=search))
        return qs


class MyTokenObtainPairSerializer(TokenObtainPairSerializer):
    """扩展 JWT Serializer，在 token 响应中附带用户信息"""

    def validate(self, attrs):
        data = super().validate(attrs)
        user = self.user
        data["user"] = {
            "id": user.id,
            "username": user.username,
            "email": user.email or "",
            "first_name": user.first_name or "",
            "last_name": user.last_name or "",
            "is_staff": user.is_staff,
            "is_active": user.is_active,
            "groups": list(user.groups.values_list("name", flat=True)),
        }
        return data


class MyTokenObtainPairView(TokenObtainPairView):
    """登录接口：POST /api/token/ — 返回格式匹配前端 authService.ts 预期"""
    serializer_class = MyTokenObtainPairSerializer
    permission_classes = [AllowAny]

    def post(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        if serializer.is_valid():
            return Response(
                {
                    "status": "success",
                    "code": 200,
                    "message": "登录成功",
                    "data": serializer.validated_data,
                },
                status=status.HTTP_200_OK,
            )
        return Response(
            {
                "status": "error",
                "code": 401,
                "message": "用户名或密码错误",
                "data": None,
            },
            status=status.HTTP_401_UNAUTHORIZED,
        )


class UserPermissionsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, user_id):
        try:
            user = User.objects.get(id=user_id)
        except User.DoesNotExist:
            return Response(
                {"status": "error", "code": 404, "message": "用户不存在", "data": None},
                status=status.HTTP_404_NOT_FOUND,
            )
        from django.contrib.auth.models import Permission
        perms = Permission.objects.filter(user=user) | Permission.objects.filter(group__user=user)
        perm_data = [
            {"id": p.id, "name": p.name, "codename": p.codename,
             "content_type": {"id": p.content_type_id, "app_label": p.content_type.app_label, "model": p.content_type.model}}
            for p in perms.distinct()
        ]
        return Response(
            {"status": "success", "code": 200, "message": "ok", "data": perm_data, "total": len(perm_data)},
            status=status.HTTP_200_OK,
        )


class RegisterView(APIView):
    """注册接口：POST /api/accounts/register/"""
    permission_classes = [AllowAny]

    def post(self, request):
        username = request.data.get("username", "").strip()
        email = request.data.get("email", "").strip()
        password = request.data.get("password", "")

        if not username or not password:
            return Response(
                {"status": "error", "code": 400, "message": "用户名和密码不能为空", "data": None},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if User.objects.filter(username=username).exists():
            return Response(
                {"status": "error", "code": 400, "message": "用户名已存在", "data": None},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if email and User.objects.filter(email=email).exists():
            return Response(
                {"status": "error", "code": 400, "message": "邮箱已被注册", "data": None},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            validate_password(password)
        except ValidationError as e:
            return Response(
                {"status": "error", "code": 400, "message": "; ".join(e.messages), "data": None},
                status=status.HTTP_400_BAD_REQUEST,
            )

        user = User.objects.create_user(
            username=username,
            email=email or "",
            password=password,
        )

        return Response(
            {
                "status": "success",
                "code": 201,
                "message": "注册成功",
                "data": {"id": user.id, "username": user.username, "email": user.email},
            },
            status=status.HTTP_201_CREATED,
        )
