"""
Django management command: 初始化默认系统管理员账户。

启动时自动创建 admin / Admin@123456 超级管理员，
与 JMeter / Playwright 平台保持一致的默认登录凭据。

用法: python manage.py init_default_admin
"""
from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model

User = get_user_model()


class Command(BaseCommand):
    help = '创建默认系统管理员账户 admin / Admin@123456（首次启动时调用）'

    def handle(self, *args, **kwargs):
        username = 'admin'
        password = 'Admin@123456'
        email = 'admin@company.com'

        existing = User.objects.filter(username=username).first()
        if existing:
            self.stdout.write(
                self.style.SUCCESS(f'[OK] 管理员账户已存在: {username}')
            )
            # 确保角色正确
            if not existing.is_superuser or not existing.is_staff:
                existing.is_superuser = True
                existing.is_staff = True
                existing.save()
                self.stdout.write('[INFO] 管理员权限已同步为 superuser + staff')
            return

        user = User.objects.create_superuser(
            username=username,
            email=email,
            password=password,
            is_staff=True,
            is_active=True,
        )

        self.stdout.write(
            self.style.SUCCESS(f'[INFO] 默认管理员账户已创建: {username} / {password}')
        )
        self.stdout.write(
            self.style.WARNING('[SECURITY] ⚠️  请尽快修改默认管理员密码！')
        )
