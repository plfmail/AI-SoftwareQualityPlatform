package server.model

import kotlinx.serialization.Serializable

/**
 * 统一 API 错误响应。
 * 使用 @Serializable data class 而非 Map，避免 kotlinx.serialization 混合类型序列化崩溃。
 */
@Serializable
data class ApiError(
    val code: Int,
    val msg: String
)

@Serializable
data class HealthStatus(
    val status: String,
    val redis: String,
    val agentRunning: Boolean
)
