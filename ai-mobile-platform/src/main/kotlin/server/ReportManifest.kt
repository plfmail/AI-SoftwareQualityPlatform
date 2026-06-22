package server

import server.model.ReportEvent
import java.time.Instant

// Matches the JSON structure written by agent.reporting.ReportRecorder
class TestReportManifest(
    val startedAt: String = "",
    var endedAt: String? = null,
    val scenario: String = "",
    val packageName: String = "",
    val logsEnabled: Boolean = true,
    val screenshotsEnabled: Boolean = true,
    val recordingEnabled: Boolean = false,
    var status: String = "running",
    val videoChunks: MutableList<String> = mutableListOf(),
    val events: MutableList<ReportEvent> = mutableListOf()
)

fun calculateDuration(startedAt: String, endedAt: String?): Long {
    if (endedAt.isNullOrBlank()) return 0
    return try {
        val start = Instant.parse(startedAt)
        val end = Instant.parse(endedAt)
        java.time.Duration.between(start, end).toMillis()
    } catch (e: Exception) {
        0
    }
}
