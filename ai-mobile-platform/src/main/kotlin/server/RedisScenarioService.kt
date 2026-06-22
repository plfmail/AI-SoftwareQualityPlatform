package server

import com.fasterxml.jackson.databind.ObjectMapper
import com.fasterxml.jackson.module.kotlin.readValue
import com.fasterxml.jackson.module.kotlin.registerKotlinModule
import server.model.*
import java.util.UUID

class RedisScenarioService {
    private val jedis = RedisClient.jedis
    private val objectMapper = ObjectMapper().registerKotlinModule()
    private val scenarioIndexKey = "scenarios"

    private fun scenarioKey(id: String) = "scenario:$id"

    fun list(): ScenarioListResponse {
        val ids = jedis.smembers(scenarioIndexKey)
        val scenarios = ids.mapNotNull { id ->
            jedis.hgetAll(scenarioKey(id))?.takeIf { it.isNotEmpty() }?.toScenario()
        }
        return ScenarioListResponse(data = ScenarioList(scenarios.sortedByDescending { it.updatedAt }, scenarios.size))
    }

    fun get(id: String): ScenarioResponse {
        val scenario = jedis.hgetAll(scenarioKey(id))?.takeIf { it.isNotEmpty() }?.toScenario()
        return if (scenario != null) {
            ScenarioResponse(data = scenario)
        } else {
            ScenarioResponse(code = 404, msg = "Scenario not found")
        }
    }

    fun create(req: CreateScenarioRequest): ScenarioResponse {
        val now = java.time.LocalDateTime.now().toString()
        val scenario = TestScenario(
            id = UUID.randomUUID().toString(),
            name = req.name.ifBlank { req.goal.take(50) },
            goal = req.goal,
            steps = req.steps,
            platform = req.platform,
            status = req.status,
            userId = req.userId,
            createdAt = now,
            updatedAt = now
        )

        jedis.hset(scenarioKey(scenario.id), scenario.toMap())
        jedis.sadd(scenarioIndexKey, scenario.id)

        return ScenarioResponse(data = scenario)
    }

    fun update(id: String, req: CreateScenarioRequest): ScenarioResponse {
        if (!jedis.exists(scenarioKey(id))) {
            return ScenarioResponse(code = 404, msg = "Scenario not found")
        }

        val existing = jedis.hgetAll(scenarioKey(id)).toScenario()
        val updated = existing.copy(
            name = req.name.ifBlank { existing.name },
            goal = req.goal.ifBlank { existing.goal },
            steps = req.steps.ifEmpty { existing.steps },
            platform = req.platform.ifBlank { existing.platform },
            status = req.status.ifBlank { existing.status },
            userId = req.userId.ifBlank { existing.userId },
            updatedAt = java.time.LocalDateTime.now().toString()
        )

        jedis.hset(scenarioKey(id), updated.toMap())
        return ScenarioResponse(data = updated)
    }

    fun delete(id: String): ScenarioResponse {
        if (!jedis.exists(scenarioKey(id))) {
            return ScenarioResponse(code = 404, msg = "Scenario not found")
        }
        jedis.del(scenarioKey(id))
        jedis.srem(scenarioIndexKey, id)
        return ScenarioResponse(msg = "Scenario deleted")
    }

    private fun TestScenario.toMap(): Map<String, String> = mapOf(
        "id" to id,
        "name" to name,
        "goal" to goal,
        "steps" to objectMapper.writeValueAsString(steps),
        "platform" to platform,
        "status" to status,
        "userId" to userId,
        "createdAt" to createdAt,
        "updatedAt" to updatedAt
    )

    private fun Map<String, String>.toScenario(): TestScenario = TestScenario(
        id = this["id"] ?: "",
        name = this["name"] ?: "",
        goal = this["goal"] ?: "",
        steps = this["steps"]?.let { objectMapper.readValue<List<TestStep>>(it) } ?: emptyList(),
        platform = this["platform"] ?: "android",
        status = this["status"] ?: "active",
        userId = this["userId"] ?: "",
        createdAt = this["createdAt"] ?: "",
        updatedAt = this["updatedAt"] ?: ""
    )
}
