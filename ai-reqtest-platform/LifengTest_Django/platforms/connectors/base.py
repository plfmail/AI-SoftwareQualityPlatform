"""可插拔平台连接器抽象基类 + 标准化数据结构"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field, asdict
from typing import Any, Optional
import httpx


# ── 标准化数据类 ───────────────────────────────────────────

@dataclass
class TestScript:
    """标准化测试脚本对象"""
    external_id: str                    # 外部平台的脚本 ID
    name: str                          # 脚本名称
    platform_type: str                 # jmeter | playwright | ...
    status: str = "pending"            # pending | generated | failed
    raw: dict = field(default_factory=dict)  # 平台原始返回


@dataclass
class TestExecution:
    """标准化执行对象"""
    execution_id: str                  # 外部平台的执行 ID
    script_id: str = ""                # 关联的脚本 ID
    status: str = "pending"            # pending | running | completed | failed | stalled
    progress: float = 0.0              # 0-100
    report_url: Optional[str] = None   # 报告链接
    summary: Optional[str] = None      # 摘要文字
    started_at: Optional[str] = None
    raw: dict = field(default_factory=dict)


@dataclass
class PlatformStats:
    """标准化平台统计 — Dashboard 直接消费"""
    platform_type: str
    platform_name: str
    total: int = 0
    completed: int = 0
    failed: int = 0
    running: int = 0
    stalled: int = 0
    extra: dict = field(default_factory=dict)  # 平台独有的细分数据


# ── 抽象基类 ───────────────────────────────────────────────

class BaseConnector(ABC):
    """
    平台连接器抽象基类。

    每个外部平台对应一个 Connector 子类，实现：
      - get_stats()          → Dashboard 统计
      - generate_test_script()  → AI 生成测试脚本
      - execute_test()          → 执行测试
      - get_execution_status()  → 查询执行状态

    可选覆写:
      - get_report()            → 获取报告详情
      - health_check()          → 健康检查
    """

    def __init__(self, config):
        self.config = config          # PlatformConfig 实例
        self.base_url = config.base_url.rstrip("/")
        self._client: Optional[httpx.AsyncClient] = None

    def _build_headers(self) -> dict:
        """构建请求头"""
        h = {
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        if self.config.api_key:
            h["Authorization"] = f"Bearer {self.config.api_key}"
        custom = self.config.config_json.get("headers", {})
        h.update(custom)
        return h

    def _build_params(self, binding=None) -> dict:
        """
        注入项目绑定参数。
        Connector 实现可调用此方法获取 external_project_id / target_url 等。
        """
        params = {}
        if binding:
            params["external_project_id"] = binding.external_project_id or ""
            params["external_env"] = binding.external_env or "production"
            params["target_url"] = binding.target_url or ""
            params.update(binding.config_override or {})
        return params

    @property
    def client(self) -> httpx.AsyncClient:
        if self._client is None:
            timeout = self.config.config_json.get("timeout", 30)
            self._client = httpx.AsyncClient(
                base_url=self.base_url,
                headers=self._build_headers(),
                timeout=httpx.Timeout(timeout),
            )
        return self._client

    async def close(self):
        if self._client:
            await self._client.aclose()
            self._client = None

    # ── 必须实现的抽象方法 ──

    @abstractmethod
    async def get_stats(self, binding=None) -> PlatformStats:
        """获取平台统计数据，用于 Dashboard 聚合"""
        ...

    @abstractmethod
    async def generate_test_script(self, requirement_text: str, context: dict) -> TestScript:
        """根据需求文本 AI 生成测试脚本"""
        ...

    @abstractmethod
    async def execute_test(self, script_id: str, params: Optional[dict] = None) -> TestExecution:
        """执行测试"""
        ...

    @abstractmethod
    async def get_execution_status(self, execution_id: str) -> TestExecution:
        """查询执行状态"""
        ...

    # ── 可选覆写的方法 ──

    async def get_report(self, report_id: str) -> dict:
        """获取报告详情"""
        try:
            resp = await self.client.get(f"/api/report/view/{report_id}")
            resp.raise_for_status()
            return resp.json()
        except Exception:
            return {}

    async def health_check(self) -> bool:
        """健康检查"""
        try:
            resp = await self.client.get("/api/health/health")
            return resp.status_code == 200
        except Exception:
            return False
