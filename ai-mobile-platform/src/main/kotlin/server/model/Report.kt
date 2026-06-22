package server.model

import kotlinx.serialization.Serializable

@Serializable
data class TestReport(
    val id: String,
    val scenarioId: String = "",
    val scenarioName: String = "",
    val packageName: String = "",
    val status: String = "running",
    val logsEnabled: Boolean = true,
    val screenshotsEnabled: Boolean = true,
    val recordingEnabled: Boolean = false,
    val startedAt: String = "",
    val endedAt: String? = null,
    val durationMs: Long = 0,
    val events: List<ReportEvent> = emptyList(),
    val videoChunks: List<String> = emptyList(),
    val resultPath: String = "",
    val userId: String = "",
    val createdAt: String = ""
)

@Serializable
data class ReportEvent(
    val index: Int,
    val timestamp: String,
    val type: String,
    val toolName: String? = null,
    val args: String? = null,
    val result: String? = null,
    val resultPrefix: String? = null,
    val screenshotPath: String? = null,
    val message: String? = null
)

@Serializable
data class ReportList(
    val reports: List<TestReport> = emptyList(),
    val total: Int = 0
)

@Serializable
data class ReportResponse(
    val code: Int = 200,
    val msg: String = "success",
    val data: TestReport? = null
)

@Serializable
data class ReportListResponse(
    val code: Int = 200,
    val msg: String = "success",
    val data: ReportList = ReportList()
)
