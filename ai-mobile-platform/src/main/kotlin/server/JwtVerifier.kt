package server

import com.auth0.jwt.JWT
import com.auth0.jwt.algorithms.Algorithm
import com.auth0.jwt.exceptions.JWTVerificationException

/**
 * JWT 令牌验证器，与 Portal 共享同一密钥。
 * 替代之前 nginx auth_request 的职责。
 */
object JwtVerifier {
    private val secret: String = System.getenv("SHARED_JWT_SECRET")
        ?: "ai-platform-sso-secret-2026-v1"

    private val algorithm: Algorithm = Algorithm.HMAC256(secret)
    private val verifier = JWT.require(algorithm).build()

    fun verify(token: String): Map<String, Any?>? {
        return try {
            val decoded = verifier.verify(token)
            mapOf(
                "user_id" to decoded.getClaim("user_id").asInt(),
                "username" to decoded.getClaim("username").asString(),
                "email" to decoded.getClaim("email")?.asString(),
                "role" to decoded.getClaim("role")?.asString(),
            )
        } catch (e: JWTVerificationException) {
            null
        }
    }
}
