package server

import com.fasterxml.jackson.databind.ObjectMapper
import com.fasterxml.jackson.module.kotlin.readValue
import com.fasterxml.jackson.module.kotlin.registerKotlinModule
import server.model.*
import java.util.UUID

class RedisReportService {
    private val jedis = RedisClient.jedis
    private val objectMapper = ObjectMapper().registerKotlinModule()
    private val reportIndexKey = "reports"

    private fun reportKey(id: String) = "report:$id"

    fun list(): ReportListResponse {
        val ids = jedis.smembers(reportIndexKey)
        val reports = ids.mapNotNull { id ->
            jedis.hgetAll(reportKey(id))?.takeIf { it.isNotEmpty() }?.toReport()
        }
        return ReportListResponse(data = ReportList(reports.sortedByDescending { it.createdAt }, reports.size))
    }

    fun get(id: String): ReportResponse {
        val report = jedis.hgetAll(reportKey(id))?.takeIf { it.isNotEmpty() }?.toReport()
        return if (report != null) {
            ReportResponse(data = report)
        } else {
            ReportResponse(code = 404, msg = "Report not found")
        }
    }

    fun create(report: TestReport): ReportResponse {
        jedis.hset(reportKey(report.id), report.toMap())
        jedis.sadd(reportIndexKey, report.id)
        return ReportResponse(data = report)
    }

    fun delete(id: String): ReportResponse {
        if (!jedis.exists(reportKey(id))) {
            return ReportResponse(code = 404, msg = "Report not found")
        }
        jedis.del(reportKey(id))
        jedis.srem(reportIndexKey, id)
        return ReportResponse(msg = "Report deleted")
    }

    private fun TestReport.toMap(): Map<String, String> = mapOf(
        "id" to id,
        "scenarioId" to scenarioId,
        "scenarioName" to scenarioName,
        "packageName" to packageName,
        "status" to status,
        "logsEnabled" to logsEnabled.toString(),
        "screenshotsEnabled" to screenshotsEnabled.toString(),
        "recordingEnabled" to recordingEnabled.toString(),
        "startedAt" to startedAt,
        "endedAt" to (endedAt ?: ""),
        "durationMs" to durationMs.toString(),
        "events" to objectMapper.writeValueAsString(events),
        "videoChunks" to objectMapper.writeValueAsString(videoChunks),
        "resultPath" to resultPath,
        "userId" to userId,
        "createdAt" to createdAt
    )

    private fun Map<String, String>.toReport(): TestReport = TestReport(
        id = this["id"] ?: "",
        scenarioId = this["scenarioId"] ?: "",
        scenarioName = this["scenarioName"] ?: "",
        packageName = this["packageName"] ?: "",
        status = this["status"] ?: "running",
        logsEnabled = this["logsEnabled"]?.toBoolean() ?: true,
        screenshotsEnabled = this["screenshotsEnabled"]?.toBoolean() ?: true,
        recordingEnabled = this["recordingEnabled"]?.toBoolean() ?: false,
        startedAt = this["startedAt"] ?: "",
        endedAt = this["endedAt"]?.takeIf { it.isNotBlank() },
        durationMs = this["durationMs"]?.toLongOrNull() ?: 0,
        events = this["events"]?.let { objectMapper.readValue<List<ReportEvent>>(it) } ?: emptyList(),
        videoChunks = this["videoChunks"]?.let { objectMapper.readValue<List<String>>(it) } ?: emptyList(),
        resultPath = this["resultPath"] ?: "",
        userId = this["userId"] ?: "",
        createdAt = this["createdAt"] ?: ""
    )
}
