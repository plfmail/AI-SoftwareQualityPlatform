"""可插拔连接器注册中心 — 统一管理所有平台连接器实例"""

import asyncio
import logging
from typing import Optional

from django.core.cache import cache
from django.db.models import QuerySet

from platforms.models import PlatformConfig, ProjectPlatformBinding

logger = logging.getLogger(__name__)


class PlatformRegistry:
    """
    连接器注册中心。

    用法:
        # 启动时注册（在 AppConfig.ready() 里调用）
        PlatformRegistry.register("jmeter", JMeterConnector)

        # 获取单个平台的 Connector
        conn = await PlatformRegistry.get_connector(platform_config)

        # Dashboard 聚合：获取项目下所有平台的统计
        stats = await PlatformRegistry.get_stats_for_project(project_id)

        # 泛化调用：对所有绑定平台执行某个操作
        results = await PlatformRegistry.call_all(project_id, "execute_test", script_id="123")
    """

    _connectors: dict = {}       # platform_type → Connector 类
    _instances: dict = {}        # platform_config_id → Connector 实例

    # ── 注册 ─────────────────────────────────────────────

    @classmethod
    def register(cls, platform_type: str, connector_cls: type):
        """注册一个平台连接器类"""
        cls._connectors[platform_type] = connector_cls
        logger.info(f"[PlatformRegistry] Registered connector: {platform_type} -> {connector_cls.__name__}")

    @classmethod
    def get_registered_types(cls) -> list:
        """获取所有已注册的平台类型"""
        return list(cls._connectors.keys())

    # ── 实例获取 ─────────────────────────────────────────

    @classmethod
    async def get_connector(cls, config: PlatformConfig):
        """
        获取指定 PlatformConfig 对应的连接器实例（惰性创建）。
        """
        if config.id not in cls._instances:
            conn_cls = cls._connectors.get(config.platform_type)
            if not conn_cls:
                raise ValueError(
                    f"未注册的平台类型: {config.platform_type}。"
                    f"可用类型: {list(cls._connectors.keys())}"
                )
            cls._instances[config.id] = conn_cls(config)
        return cls._instances[config.id]

    @classmethod
    async def get_connector_by_binding(cls, binding: ProjectPlatformBinding):
        """通过绑定关系获取 Connector"""
        return await cls.get_connector(binding.platform)

    @classmethod
    async def invalidate(cls, config_id: int):
        """使缓存实例失效（平台配置变更后调用）"""
        inst = cls._instances.pop(config_id, None)
        if inst:
            await inst.close()
            logger.info(f"[PlatformRegistry] Invalidated connector for config_id={config_id}")

    # ── Dashboard 聚合 ───────────────────────────────────

    @classmethod
    async def get_stats_for_project(cls, project_id: int) -> list:
        """
        Dashboard 专用：获取项目下所有活跃平台的统计数据。

        返回: [PlatformStats, ...]
        """
        from platforms.connectors.base import PlatformStats

        bindings = ProjectPlatformBinding.objects.filter(
            project_id=project_id,
            is_active=True,
            platform__is_active=True,
        ).select_related("platform")

        stats_list = []
        for binding in bindings:
            try:
                connector = await cls.get_connector(binding.platform)
                stats = await connector.get_stats(binding)
                stats_list.append(stats)
            except Exception as e:
                logger.error(
                    f"[PlatformRegistry] Failed to get stats for "
                    f"project={project_id} platform={binding.platform.name}: {e}"
                )
                # 即使某个平台挂了，也返回 degraded 状态，不阻断整体聚合
                from platforms.connectors.base import PlatformStats
                stats_list.append(PlatformStats(
                    platform_type=binding.platform.platform_type,
                    platform_name=binding.platform.name,
                ))

        return stats_list

    # ── 泛化调用 ─────────────────────────────────────────

    @classmethod
    async def call_all(
        cls,
        project_id: int,
        method_name: str,
        *,
        platform_types: Optional[list] = None,
        **kwargs,
    ) -> dict:
        """
        对项目下所有（或指定类型的）绑定平台执行同名方法。
        用于需求评审回调等场景 — 一键触达所有平台。

        用法:
            results = await PlatformRegistry.call_all(
                project_id=1,
                method_name="generate_test_script",
                requirement_text="登录功能需求...",
                context={"target_url": "https://..."},
            )

        返回:
            {"jmeter_1": TestScript(...), "playwright_2": TestScript(...), ...}
        """
        qs: QuerySet = ProjectPlatformBinding.objects.filter(
            project_id=project_id,
            is_active=True,
            platform__is_active=True,
        ).select_related("platform")

        if platform_types:
            qs = qs.filter(platform__platform_type__in=platform_types)

        tasks = {}
        async for binding in qs.aiterator():
            try:
                connector = await cls.get_connector(binding.platform)
                method = getattr(connector, method_name)
                key = f"{binding.platform.platform_type}_{binding.platform.id}"
                tasks[key] = method(**kwargs)
            except Exception as e:
                logger.error(f"[PlatformRegistry] call_all setup failed for {binding}: {e}")

        results = await asyncio.gather(*tasks.values(), return_exceptions=True)
        return {
            key: (str(r) if isinstance(r, Exception) else r)
            for key, r in zip(tasks.keys(), results)
        }

    # ── 健康检查 ─────────────────────────────────────────

    @classmethod
    async def health_check_all(cls) -> dict:
        """检查所有活跃平台的健康状态"""
        configs = PlatformConfig.objects.filter(is_active=True)
        results = {}
        for cfg in configs:
            try:
                conn = await cls.get_connector(cfg)
                results[cfg.name] = await conn.health_check()
            except Exception:
                results[cfg.name] = False
        return results

    # ── 清理 ─────────────────────────────────────────────

    @classmethod
    async def close_all(cls):
        """关闭所有连接器（Shutdown hook）"""
        for conn in list(cls._instances.values()):
            await conn.close()
        cls._instances.clear()
        logger.info("[PlatformRegistry] All connectors closed.")
