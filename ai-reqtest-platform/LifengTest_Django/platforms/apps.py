from django.apps import AppConfig

class PlatformsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "platforms"
    verbose_name = "测试平台配置"

    def ready(self):
        """启动时自动注册所有平台连接器"""
        from platforms.registry import PlatformRegistry
        from platforms.connectors.jmeter import JMeterConnector
        from platforms.connectors.playwright import PlaywrightConnector

        PlatformRegistry.register("jmeter", JMeterConnector)
        PlatformRegistry.register("nmap", JMeterConnector)       # Nmap 挂载在 JMeter 平台内
        PlatformRegistry.register("playwright", PlaywrightConnector)
        # SonarQube 是独立服务（未部署），暂不注册 Connector
        # 未来新增平台在此注册，例如:
        # PlatformRegistry.register("k6", K6Connector)
        # PlatformRegistry.register("selenium", SeleniumConnector)
