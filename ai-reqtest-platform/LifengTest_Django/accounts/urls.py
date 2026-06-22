from django.urls import path
from django.urls import include
from rest_framework.routers import DefaultRouter
from .views import RegisterView, UserPermissionsView, UserViewSet

router = DefaultRouter()
router.register(r'users', UserViewSet)

urlpatterns = [
    path('', include(router.urls)),
    path("register/", RegisterView.as_view(), name="register"),
    path("users/<int:user_id>/permissions/", UserPermissionsView.as_view(), name="user_permissions"),
]
