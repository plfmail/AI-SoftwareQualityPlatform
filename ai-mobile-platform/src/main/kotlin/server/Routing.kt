package server

import agent.MobileTestAgent
import agent.reporting.ReportRecorder
import io.ktor.http.*
import io.ktor.server.application.*
import io.ktor.server.request.*
import io.ktor.server.response.*
import io.ktor.server.routing.*
import com.fasterxml.jackson.databind.ObjectMapper
import com.fasterxml.jackson.module.kotlin.readValue
import com.fasterxml.jackson.module.kotlin.registerKotlinModule
import server.model.*
import java.io.File
import java.time.Instant
import java.util.UUID

fun Application.configureRouting() {
    val appClassLoader = javaClass.classLoader
    val homePath = System.getenv("HOME_PATH") ?: "/app/output"
    val userService = RedisUserService()
    val scenarioService = RedisScenarioService()
    val reportService = RedisReportService()

    routing {
        get("/health") {
            val redisOk = try { RedisClient.ping() == "PONG" } catch (_: Exception) { false }
            call.respond(
                HealthStatus(
                    status = "ok",
                    redis = if (redisOk) "connected" else "disconnected",
                    agentRunning = MobileTestAgent.isRunning
                )
            )
        }

        route("/api") {
            // === JWT 验证拦截器：所有 /api/* 请求必须先通过 token 验证 ===
            intercept(ApplicationCallPipeline.Call) {
                val token = call.extractToken()
                if (token == null || JwtVerifier.verify(token) == null) {
                    call.respond(HttpStatusCode.Unauthorized, ApiError(code = 401, msg = "Invalid or missing token"))
                    return@intercept finish()
                }
            }

            post("/run-test") {
                if (MobileTestAgent.isRunning) {
                    return@post call.respondText("A test is already running", status = HttpStatusCode.Conflict)
                }
                try {
                    val request = call.receive<AgentRequest>()
                    val goal = request.goal.trim()
                    val packageName = request.packageName.trim()
                    val stepsAsStrings = request.steps
                    if (goal.isBlank()) {
                        return@post call.respondText("Missing goal", status = HttpStatusCode.BadRequest)
                    }
                    if (packageName.isBlank()) {
                        return@post call.respondText("Missing packageName", status = HttpStatusCode.BadRequest)
                    }
                    if (stepsAsStrings.isEmpty()) {
                        return@post call.respondText("Missing steps", status = HttpStatusCode.BadRequest)
                    }

                    val cfg = MobileTestAgent.currentConfig
                    val llmName = (cfg.executorInfo::class.simpleName ?: "Unknown").removeSuffix("Executor")
                    val toggles = buildList {
                        add("LLM: $llmName")
                        if (cfg.logsEnabled) add("Logs enabled")
                        if (cfg.screenshotsEnabled) add("Screenshots enabled")
                        if (cfg.recordingEnabled) add("Recording enabled")
                    }.joinToString(" | ")
                    println(
                        "\n###### API REQUEST\n" +
                                "\n * Goal: $goal" +
                                "\n * App: $packageName" +
                                "\n * Settings: $toggles" +
                                "\n * Steps: $stepsAsStrings" +
                                "\n######\n"
                    )
                    val reportId = UUID.randomUUID().toString()
                    val startedAt = java.time.Instant.now().toString()
                    val result = MobileTestAgent.runAgent(goal, packageName, stepsAsStrings)

                    var reportSaveError: String? = null
                    try {
                        val manifestFile = File(ReportRecorder.rootDir, "manifest.json")
                        val manifest = if (manifestFile.exists()) {
                            ObjectMapper().registerKotlinModule().readValue<TestReportManifest>(manifestFile.readText())
                        } else null

                        if (manifest != null) {
                            val report = TestReport(
                                id = reportId,
                                scenarioId = "",
                                scenarioName = goal,
                                packageName = packageName,
                                status = manifest.status,
                                logsEnabled = manifest.logsEnabled,
                                screenshotsEnabled = manifest.screenshotsEnabled,
                                recordingEnabled = manifest.recordingEnabled,
                                startedAt = manifest.startedAt,
                                endedAt = manifest.endedAt,
                                durationMs = calculateDuration(manifest.startedAt, manifest.endedAt),
                                events = manifest.events,
                                videoChunks = manifest.videoChunks,
                                resultPath = "reports/latest",
                                createdAt = startedAt
                            )
                            reportService.create(report)
                        }
                    } catch (e: Exception) {
                        System.err.println("[Report Save] Failed to save report to Redis: ${e.message}")
                        reportSaveError = e.message
                    }

                    val finalResult = if (reportSaveError != null) {
                        "$result\n[WARNING] Report save failed: $reportSaveError"
                    } else {
                        result
                    }
                    call.respond(finalResult)
                } catch (e: Exception) {
                    e.printStackTrace()
                    call.respondText(
                        "Error: ${e::class.simpleName}: ${e.message}",
                        status = HttpStatusCode.InternalServerError
                    )
                }
            }

            post("/stop-test") {
                val stopped = MobileTestAgent.stop()
                if (stopped) {
                    call.respondText("Test stopped", status = HttpStatusCode.OK)
                } else {
                    call.respondText("No test is running", status = HttpStatusCode.Conflict)
                }
            }

            get("/report") {
                val manifest = File(ReportRecorder.rootDir, "manifest.json")
                if (!manifest.exists()) {
                    return@get call.respondText("No report available", status = HttpStatusCode.NotFound)
                }
                call.respondText(manifest.readText(), ContentType.Application.Json, HttpStatusCode.OK)
            }

            get("/report/file") {
                val rel = call.request.queryParameters["path"]
                if (rel.isNullOrBlank()) {
                    return@get call.respondText("Missing path", status = HttpStatusCode.BadRequest)
                }
                val root = ReportRecorder.rootDir.canonicalFile
                val target = File(root, rel).canonicalFile
                if (!target.path.startsWith(root.path + File.separator) && target.path != root.path) {
                    return@get call.respondText("Forbidden", status = HttpStatusCode.Forbidden)
                }
                if (!target.exists() || !target.isFile) {
                    return@get call.respondText("Not found", status = HttpStatusCode.NotFound)
                }
                val contentType = when (target.extension.lowercase()) {
                    "png" -> ContentType.Image.PNG
                    "jpg", "jpeg" -> ContentType.Image.JPEG
                    "mp4" -> ContentType.Video.MP4
                    "json" -> ContentType.Application.Json
                    "txt", "log" -> ContentType.Text.Plain
                    else -> ContentType.Application.OctetStream
                }
                call.respondBytes(target.readBytes(), contentType)
            }

            post("/config") {
                try {
                    val configApi = call.receive<MobileTesterConfigAPI>()
                    MobileTestAgent.updateConfiguration(configApi.toMobileConfig())
                    println("Configuration updated: $configApi")
                    call.respond(HttpStatusCode.OK, "Configuration updated successfully")
                } catch (e: Exception) {
                    call.respond(HttpStatusCode.BadRequest, "Invalid configuration: ${e.message}")
                }
            }

            // === 用户管理 ===
            get("/users") {
                call.respond(userService.list())
            }

            post("/users") {
                try {
                    val req = call.receive<CreateUserRequest>()
                    val result = userService.create(req)
                    call.respond(HttpStatusCode.fromValue(result.code), result)
                } catch (e: Exception) {
                    call.respond(HttpStatusCode.BadRequest, ApiError(code = 400, msg = e.message ?: "Invalid request"))
                }
            }

            delete("/users/{id}") {
                val id = call.parameters["id"]
                if (id.isNullOrBlank()) {
                    call.respond(HttpStatusCode.BadRequest, ApiError(code = 400, msg = "Missing user id"))
                    return@delete
                }
                val result = userService.delete(id)
                call.respond(HttpStatusCode.fromValue(result.code), result)
            }

            delete("/users") {
                call.respond(HttpStatusCode.BadRequest, ApiError(code = 400, msg = "Missing user id"))
            }

            delete("/users/") {
                call.respond(HttpStatusCode.BadRequest, ApiError(code = 400, msg = "Missing user id"))
            }

            // === 测试场景/脚本管理 ===
            get("/scenarios") {
                call.respond(scenarioService.list())
            }

            get("/scenarios/{id}") {
                val id = call.parameters["id"]
                if (id.isNullOrBlank()) {
                    call.respond(HttpStatusCode.BadRequest, ApiError(code = 400, msg = "Missing scenario id"))
                    return@get
                }
                val result = scenarioService.get(id)
                call.respond(HttpStatusCode.fromValue(result.code), result)
            }

            post("/scenarios") {
                try {
                    val req = call.receive<CreateScenarioRequest>()
                    call.respond(scenarioService.create(req))
                } catch (e: Exception) {
                    call.respond(HttpStatusCode.BadRequest, ApiError(code = 400, msg = e.message ?: "Invalid request"))
                }
            }

            put("/scenarios") {
                call.respond(HttpStatusCode.BadRequest, ApiError(code = 400, msg = "Missing scenario id"))
            }

            put("/scenarios/") {
                call.respond(HttpStatusCode.BadRequest, ApiError(code = 400, msg = "Missing scenario id"))
            }

            put("/scenarios/{id}") {
                val id = call.parameters["id"]
                if (id.isNullOrBlank()) {
                    call.respond(HttpStatusCode.BadRequest, ApiError(code = 400, msg = "Missing scenario id"))
                    return@put
                }
                try {
                    val req = call.receive<CreateScenarioRequest>()
                    val result = scenarioService.update(id, req)
                    call.respond(HttpStatusCode.fromValue(result.code), result)
                } catch (e: Exception) {
                    call.respond(HttpStatusCode.BadRequest, ApiError(code = 400, msg = e.message ?: "Invalid request"))
                }
            }

            delete("/scenarios/{id}") {
                val id = call.parameters["id"]
                if (id.isNullOrBlank()) {
                    call.respond(HttpStatusCode.BadRequest, ApiError(code = 400, msg = "Missing scenario id"))
                    return@delete
                }
                val result = scenarioService.delete(id)
                call.respond(HttpStatusCode.fromValue(result.code), result)
            }

            delete("/scenarios") {
                call.respond(HttpStatusCode.BadRequest, ApiError(code = 400, msg = "Missing scenario id"))
            }

            delete("/scenarios/") {
                call.respond(HttpStatusCode.BadRequest, ApiError(code = 400, msg = "Missing scenario id"))
            }

            // === 测试报告管理 ===
            get("/reports") {
                call.respond(reportService.list())
            }

            get("/reports/{id}") {
                val id = call.parameters["id"]
                if (id.isNullOrBlank()) {
                    call.respond(HttpStatusCode.BadRequest, ApiError(code = 400, msg = "Missing report id"))
                    return@get
                }
                val result = reportService.get(id)
                call.respond(HttpStatusCode.fromValue(result.code), result)
            }

            delete("/reports/{id}") {
                val id = call.parameters["id"]
                if (id.isNullOrBlank()) {
                    call.respond(HttpStatusCode.BadRequest, ApiError(code = 400, msg = "Missing report id"))
                    return@delete
                }
                val result = reportService.delete(id)
                call.respond(HttpStatusCode.fromValue(result.code), result)
            }

            delete("/reports") {
                call.respond(HttpStatusCode.BadRequest, ApiError(code = 400, msg = "Missing report id"))
            }

            delete("/reports/") {
                call.respond(HttpStatusCode.BadRequest, ApiError(code = 400, msg = "Missing report id"))
            }
        }

        // 静态文件 + SPA fallback（无需 auth）
        route("/{path...}") {
            handle {
                val segments = call.parameters.getAll("path") ?: emptyList()
                val resourcePath = if (segments.isEmpty()) "static/index.html"
                else "static/${segments.joinToString("/")}"

                var stream = appClassLoader.getResourceAsStream(resourcePath)
                if (stream == null) {
                    // Fallback: try without static/ prefix
                    stream = appClassLoader.getResourceAsStream(segments.joinToString("/"))
                }
                if (stream != null) {
                    val bytes = stream.use { it.readAllBytes() }
                    val ct = when {
                        resourcePath.endsWith(".html") -> ContentType.Text.Html
                        resourcePath.endsWith(".css") -> ContentType.Text.CSS
                        resourcePath.endsWith(".js") || resourcePath.endsWith(".mjs") -> ContentType.Text.JavaScript
                        resourcePath.endsWith(".json") -> ContentType.Application.Json
                        resourcePath.endsWith(".png") -> ContentType.Image.PNG
                        resourcePath.endsWith(".jpg") || resourcePath.endsWith(".jpeg") -> ContentType.Image.JPEG
                        resourcePath.endsWith(".svg") -> ContentType.Image.SVG
                        resourcePath.endsWith(".ico") -> ContentType.Image.XIcon
                        resourcePath.endsWith(".woff2") -> ContentType("font", "woff2")
                        resourcePath.endsWith(".woff") -> ContentType("font", "woff")
                        else -> ContentType.Application.OctetStream
                    }
                    call.respondBytes(bytes, ct)
                } else {
                    // SPA fallback
                    val idx = appClassLoader.getResourceAsStream("static/index.html")
                    if (idx != null) {
                        call.respondBytes(idx.use { it.readAllBytes() }, ContentType.Text.Html)
                    } else {
                        call.respondText("Not Found", status = HttpStatusCode.NotFound)
                    }
                }
            }
        }
    }
}

/**
 * 从请求中提取 JWT token。
 * 优先级：Authorization: Bearer <token> > query string ?token= > cookie token
 */
private fun ApplicationCall.extractToken(): String? {
    // Authorization: Bearer <token>
    val authHeader = request.headers["Authorization"]
    if (!authHeader.isNullOrBlank() && authHeader.startsWith("Bearer ", ignoreCase = true)) {
        return authHeader.substring(7).trim()
    }
    // query string ?token=<token>
    val queryToken = request.queryParameters["token"]
    if (!queryToken.isNullOrBlank()) return queryToken
    // cookie token=<token>
    val cookieToken = request.cookies["token"]
    if (!cookieToken.isNullOrBlank()) return cookieToken
    return null
}
