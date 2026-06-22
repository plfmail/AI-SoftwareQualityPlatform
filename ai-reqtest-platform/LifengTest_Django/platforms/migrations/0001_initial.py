# Generated migration for PlatformConfig + ProjectPlatformBinding

from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        ("projects", "0001_initial"),
    ]

    operations = [
        migrations.CreateModel(
            name="PlatformConfig",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                (
                    "name",
                    models.CharField(
                        help_text="平台实例名称，例如「生产JMeter」「测试环境Playwright」",
                        max_length=100,
                        unique=True,
                    ),
                ),
                (
                    "platform_type",
                    models.CharField(
                        choices=[
                            ("jmeter", "JMeter 性能测试"),
                            ("playwright", "Playwright UI 自动化"),
                            ("sonarqube", "SonarQube 代码安全"),
                            ("nmap", "Nmap 安全扫描"),
                        ],
                        help_text="平台类型，决定使用哪个 Connector",
                        max_length=50,
                    ),
                ),
                (
                    "base_url",
                    models.CharField(
                        help_text="平台后端地址，例如 http://ai_jmeter_backend:5000",
                        max_length=2048,
                    ),
                ),
                (
                    "api_key",
                    models.CharField(
                        blank=True,
                        default="",
                        help_text="平台 API Key / JWT Token（可选）",
                        max_length=512,
                    ),
                ),
                (
                    "is_active",
                    models.BooleanField(
                        default=True,
                        help_text="停用后 Dashboard 和 MCP 不再查询此平台",
                    ),
                ),
                (
                    "config_json",
                    models.JSONField(
                        blank=True,
                        default=dict,
                        help_text="平台特有配置（超时/重试/自定义 header 等）",
                    ),
                ),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
            ],
            options={
                "verbose_name": "测试平台配置",
                "verbose_name_plural": "测试平台配置",
                "ordering": ["platform_type", "name"],
            },
        ),
        migrations.CreateModel(
            name="ProjectPlatformBinding",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                (
                    "external_project_id",
                    models.CharField(
                        blank=True,
                        default="",
                        help_text="外部平台侧的项目/空间 ID",
                        max_length=255,
                    ),
                ),
                (
                    "external_env",
                    models.CharField(
                        blank=True,
                        default="production",
                        help_text="外部平台侧的环境标识，如 production / staging / dev",
                        max_length=100,
                    ),
                ),
                (
                    "config_override",
                    models.JSONField(
                        blank=True,
                        default=dict,
                        help_text="针对此绑定的配置覆写，如 target_url / threads 等",
                    ),
                ),
                (
                    "is_active",
                    models.BooleanField(default=True, help_text="绑定是否生效"),
                ),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "platform",
                    models.ForeignKey(
                        help_text="外部平台实例",
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="project_bindings",
                        to="platforms.platformconfig",
                    ),
                ),
                (
                    "project",
                    models.ForeignKey(
                        help_text="LifengTest 项目",
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="platform_bindings",
                        to="projects.project",
                    ),
                ),
            ],
            options={
                "verbose_name": "项目平台绑定",
                "verbose_name_plural": "项目平台绑定",
                "ordering": ["project", "platform__platform_type"],
                "unique_together": {("project", "platform")},
            },
        ),
    ]
