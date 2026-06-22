"""Playwright 平台连接器"""

import logging
from platforms.connectors.base import BaseConnector, PlatformStats, TestScript, TestExecution

logger = logging.getLogger(__name__)


class PlaywrightConnector(BaseConnector):
    """Playwright UI 自动化 + Pytest 白盒 + SonarQube 安全平台连接器"""

    # ── Dashboard 统计 ─────────────────────────────────────

    async def get_stats(self, binding=None) -> PlatformStats:
        try:
            resp = await self.client.get("/api/dashboard/stats")
            resp.raise_for_status()
            data = resp.json()

            total = data.get("total", {})
            return PlatformStats(
                platform_type="playwright",
                platform_name=self.config.name,
                total=total.get("total", 0),
                completed=total.get("completed", 0),
                failed=total.get("failed", 0),
                running=total.get("running", 0),
                stalled=total.get("stalled", 0),
                extra={
                    "playwright": data.get("Playwright", {}),
                    "pyunit": data.get("Pyunit", {}),
                    "reports": data.get("reports", 0),
                },
            )
        except Exception as e:
            logger.warning(f"[PlaywrightConnector] get_stats failed: {e}")
            return PlatformStats(
                platform_type="playwright",
                platform_name=self.config.name,
            )

    # ── UI 脚本生成 ────────────────────────────────────────

    async def generate_test_script(self, requirement_text: str, context: dict) -> TestScript:
        resp = await self.client.post("/api/playwright/generate", json={
            "requirement": requirement_text,
            "target_url": context.get("target_url", ""),
            "browser": context.get("browser", "chromium"),
        })
        resp.raise_for_status()
        data = resp.json()
        return TestScript(
            external_id=str(data.get("script_id", "")),
            name=data.get("name", "Playwright Script"),
            platform_type="playwright",
            status=data.get("status", "generated"),
            raw=data,
        )

    # ── 执行 ───────────────────────────────────────────────

    async def execute_test(self, script_id: str, params: dict = None) -> TestExecution:
        payload = {"script_id": script_id}
        if params:
            payload.update(params)
        resp = await self.client.post("/api/playwright/execute", json=payload)
        resp.raise_for_status()
        data = resp.json()
        return TestExecution(
            execution_id=str(data.get("execution_id", data.get("script_id", ""))),
            script_id=script_id,
            status="running",
            progress=0.0,
            started_at=data.get("started_at", data.get("created_at")),
            raw=data,
        )

    async def get_execution_status(self, execution_id: str) -> TestExecution:
        resp = await self.client.get(f"/api/playwright/status/{execution_id}")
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
                **data,
            }
        except Exception:
            return {}

    # ── 安全扫描 (SonarQube) ───────────────────────────────

    async def run_security_scan(self, project_key: str) -> dict:
        """触发 SonarQube 安全扫描"""
        resp = await self.client.post("/api/sonarqube/trigger", json={
            "project_key": project_key,
        })
        resp.raise_for_status()
        data = resp.json()
        return {"task_id": data.get("task_id", ""), **data}

    # ── 白盒测试 (Pytest) ─────────────────────────────────

    async def generate_whitebox_case(self, requirement_text: str, context: dict) -> TestScript:
        """生成 Pytest 白盒测试用例"""
        resp = await self.client.post("/api/pytest/generate", json={
            "requirement": requirement_text,
            "project_key": context.get("project_key", ""),
        })
        resp.raise_for_status()
        data = resp.json()
        return TestScript(
            external_id=str(data.get("script_id", data.get("scan_id", ""))),
            name=data.get("name", "Pytest Case"),
            platform_type="playwright",  # Pytest 归属 playwright 平台
            status=data.get("status", "generated"),
            raw=data,
        )
