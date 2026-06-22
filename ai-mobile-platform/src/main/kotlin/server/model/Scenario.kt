package server.model

import kotlinx.serialization.Serializable

@Serializable
data class TestScenario(
    val id: String,
    val name: String = "",
    val goal: String = "",
    val steps: List<TestStep> = emptyList(),
    val platform: String = "android",
    val status: String = "active",
    val userId: String = "",
    val createdAt: String = "",
    val updatedAt: String = ""
)

@Serializable
data class TestStep(
    val id: Int,
    val description: String
)

@Serializable
data class ScenarioList(
    val scenarios: List<TestScenario> = emptyList(),
    val total: Int = 0
)

@Serializable
data class CreateScenarioRequest(
    val name: String = "",
    val goal: String = "",
    val steps: List<TestStep> = emptyList(),
    val platform: String = "android",
    val status: String = "active",
    val userId: String = ""
)

@Serializable
data class ScenarioResponse(
    val code: Int = 200,
    val msg: String = "success",
    val data: TestScenario? = null
)

@Serializable
data class ScenarioListResponse(
    val code: Int = 200,
    val msg: String = "success",
    val data: ScenarioList = ScenarioList()
)
