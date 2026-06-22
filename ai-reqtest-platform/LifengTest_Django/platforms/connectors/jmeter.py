"""JMeter 平台连接器"""

import logging
from platforms.connectors.base import BaseConnector, PlatformStats, TestScript, TestExecution

logger = logging.getLogger(__name__)


class JMeterConnector(BaseConnector):
    """JMeter 性能测试平台连接器"""

    # ── Dashboard 统计 ─────────────────────────────────────

    async def get_stats(self, binding=None) -> PlatformStats:
        try:
            resp = await self.client.get("/api/dashboard/stats")
            resp.raise_for_status()
            data = resp.json()

            total = data.get("total", {})
            return PlatformStats(
                platform_type="jmeter",
                platform_name=self.config.name,
                total=total.get("total", 0),
                completed=total.get("completed", 0),
                failed=total.get("failed", 0),
                running=total.get("running", 0),
                stalled=total.get("stalled", 0),
                extra={
                    "jmeter": data.get("jmeter", {}),
                    "nmap": data.get("nmap", {}),
                    "reports": data.get("reports", 0),
                },
            )
        except Exception as e:
            logger.warning(f"[JMeterConnector] get_stats failed: {e}")
            return PlatformStats(
                platform_type="jmeter",
                platform_name=self.config.name,
            )

    # ── 脚本生成 ───────────────────────────────────────────

    async def generate_test_script(self, requirement_text: str, context: dict) -> TestScript:
        resp = await self.client.post("/api/script/generate", json={
            "requirement": requirement_text,
            "target_url": context.get("target_url", ""),
            "threads": context.get("threads", 100),
        })
        resp.raise_for_status()
        data = resp.json()
        return TestScript(
            external_id=str(data.get("script_id", data.get("task_id", ""))),
            name=data.get("name", data.get("task_name", "JMeter Script")),
            platform_type="jmeter",
            status=data.get("status", "generated"),
            raw=data,
        )

    # ── 执行 ───────────────────────────────────────────────

    async def execute_test(self, script_id: str, params: dict = None) -> TestExecution:
        payload = {"script_id": script_id}
        if params:
            payload.update(params)
        resp = await self.client.post("/api/execute/start", json=payload)
        resp.raise_for_status()
        data = resp.json()
        return TestExecution(
            execution_id=str(data.get("test_id", data.get("task_id", ""))),
            script_id=script_id,
            status="running",
            progress=0.0,
            started_at=data.get("start_time", data.get("created_at")),
            raw=data,
        )

    async def get_execution_status(self, execution_id: str) -> TestExecution:
        resp = await self.client.get(f"/api/execute/status/{execution_id}")
        resp.raise_for_status()
        data = resp.json()
        return TestExecution(
            execution_id=execution_id,
            script_id=str(data.get("script_id", "")),
            status=data.get("status", "unknown"),
            progress=float(data.get("progress", 0)),
            report_url=data.get("report_url"),
            summary=data.get("summary"),
            started_at=data.get("started_at", data.get("created_at")),
            raw=data,
        )

    # ── 报告 ───────────────────────────────────────────────

    async def get_report(self, report_id: str) -> dict:
        try:
            resp = await self.client.get(f"/api/report/view/{report_id}")
            resp.raise_for_status()
            data = resp.json()
            return {
                "report_id": report_id,
                "report_url": f"{self.base_url}/api/report/view/{report_id}",
                "download_url": f"{self.base_url}/api/report/download/{report_id}",
                "csv_url": f"{self.base_url}/api/report/download/csv/{report_id}",
                **data,
            }
        except Exception:
            return {}

    # ── 安全扫描 (Nmap) ───────────────────────────────────

    async def run_security_scan(self, target_url: str) -> dict:
        """触发 Nmap 安全扫描"""
        resp = await self.client.post("/api/nmap/generate", json={
            "target_url": target_url,
        })
        resp.raise_for_status()
        data = resp.json()
        return {"scan_id": data.get("scan_id", ""), **data}
