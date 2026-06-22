package server

import io.github.cdimascio.dotenv.dotenv
import redis.clients.jedis.JedisPooled

object RedisClient {
    private val dotenv = dotenv { ignoreIfMalformed = true; ignoreIfMissing = true }

    val jedis: JedisPooled by lazy {
        val host = dotenv["REDIS_HOST"] ?: "ai_redis"
        val port = dotenv["REDIS_PORT"]?.toIntOrNull() ?: 6379

        JedisPooled(host, port)
    }

    fun ping(): String {
        return jedis.ping()
    }
}
