from django.db import models
from django.conf import settings


class PlatformConfig(models.Model):
    """
    可插拔测试平台配置。
    
    新增外部平台只需在此表插一条记录 + 实现对应 Connector 类。
    平台 URL、凭证等全部从数据库读取，MCP 端点不写死。
    """
    PLATFORM_TYPE_CHOICES = [
        ("jmeter", "JMeter 性能测试"),
        ("playwright", "Playwright UI 自动化"),
        ("sonarqube", "SonarQube 代码安全"),
        ("nmap", "Nmap 安全扫描"),
        # ---- 未来扩展（不需改代码，只加 choice + Connector 类） ----
        # ("k6",        "K6 性能测试"),
        # ("selenium",  "Selenium UI 自动化"),
        # ("cypress",   "Cypress E2E 测试"),
        # ("appium",    "Appium 移动端测试"),
    ]

    name = models.CharField(
        max_length=100,
        unique=True,
        help_text="平台实例名称，例如「生产JMeter」「测试环境Playwright」",
    )
    platform_type = models.CharField(
        max_length=50,
        choices=PLATFORM_TYPE_CHOICES,
        help_text="平台类型，决定使用哪个 Connector",
    )
    base_url = models.CharField(
        max_length=2048,
        help_text="平台后端地址，例如 http://ai_jmeter_backend:5000",
    )
    api_key = models.CharField(
        max_length=512,
        blank=True,
        default="",
        help_text="平台 API Key / JWT Token（可选）",
    )
    is_active = models.BooleanField(
        default=True,
        help_text="停用后 Dashboard 和 MCP 不再查询此平台",
    )
    config_json = models.JSONField(
        default=dict,
        blank=True,
        help_text="平台特有配置（超时/重试/自定义 header 等）",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "测试平台配置"
        verbose_name_plural = "测试平台配置"
        ordering = ["platform_type", "name"]

    def __str__(self):
        return f"{self.get_platform_type_display()} - {self.name}"


class ProjectPlatformBinding(models.Model):
    """
    项目-平台绑定表。
    
    解决「用户说『测 A 项目』，MCP 知道 A 在 JMeter 里是哪个项目」。
    一个 LifengTest 项目可绑定多个外部平台实例。
    """
    project = models.ForeignKey(
        "projects.Project",
        on_delete=models.CASCADE,
        related_name="platform_bindings",
        help_text="LifengTest 项目",
    )
    platform = models.ForeignKey(
        PlatformConfig,
        on_delete=models.CASCADE,
        related_name="project_bindings",
        help_text="外部平台实例",
    )
    external_project_id = models.CharField(
        max_length=255,
        blank=True,
        default="",
        help_text="外部平台侧的项目/空间 ID",
    )
    external_env = models.CharField(
        max_length=100,
        blank=True,
        default="production",
        help_text="外部平台侧的环境标识，如 production / staging / dev",
    )
    config_override = models.JSONField(
        default=dict,
        blank=True,
        help_text="针对此绑定的配置覆写，如 target_url / threads 等",
    )
    is_active = models.BooleanField(default=True, help_text="绑定是否生效")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "项目平台绑定"
        verbose_name_plural = "项目平台绑定"
        unique_together = ["project", "platform"]
        ordering = ["project", "platform__platform_type"]

    def __str__(self):
        return f"{self.project.name} ↔ {self.platform.name}"

    @property
    def target_url(self):
        """优先使用 config_override，其次查 ProjectCredential"""
        url = self.config_override.get("target_url", "")
        if url:
            return url
        # Fallback: 查项目关联的第一个凭据的 system_url
        cred = self.project.credentials.first()
        return cred.system_url if cred else ""
