package server

import com.fasterxml.jackson.databind.ObjectMapper
import com.fasterxml.jackson.module.kotlin.readValue
import com.fasterxml.jackson.module.kotlin.registerKotlinModule
import server.model.*
import java.util.UUID

class RedisUserService {
    private val jedis = RedisClient.jedis
    private val objectMapper = ObjectMapper().registerKotlinModule()
    private val userIndexKey = "users"

    private fun userKey(id: String) = "user:$id"
    private fun usernameKey(username: String) = "username:$username"

    fun list(): UserListResponse {
        val ids = jedis.smembers(userIndexKey)
        val users = ids.mapNotNull { id ->
            jedis.hgetAll(userKey(id))?.takeIf { it.isNotEmpty() }?.toUser()
        }
        return UserListResponse(data = UserList(users.sortedByDescending { it.createdAt }, users.size))
    }

    fun get(id: String): UserResponse {
        val user = jedis.hgetAll(userKey(id))?.takeIf { it.isNotEmpty() }?.toUser()
        return if (user != null) {
            UserResponse(data = user)
        } else {
            UserResponse(code = 404, msg = "User not found")
        }
    }

    fun create(req: CreateUserRequest): UserResponse {
        val username = req.username?.trim() ?: ""
        val password = req.password ?: ""
        if (username.isBlank()) {
            return UserResponse(code = 400, msg = "Username cannot be empty")
        }
        if (password.length < 6) {
            return UserResponse(code = 400, msg = "Password must be at least 6 characters")
        }
        if (jedis.exists(usernameKey(username))) {
            return UserResponse(code = 409, msg = "Username already exists")
        }

        val user = User(
            id = UUID.randomUUID().toString(),
            username = username,
            password = password,
            email = req.email,
            phone = req.phone,
            department = req.department,
            role = req.role,
            status = true,
            createdAt = java.time.LocalDateTime.now().toString()
        )

        jedis.hset(userKey(user.id), user.toMap())
        jedis.set(usernameKey(user.username), user.id)
        jedis.sadd(userIndexKey, user.id)

        return UserResponse(data = user)
    }

    fun delete(id: String): UserResponse {
        val user = jedis.hgetAll(userKey(id))?.takeIf { it.isNotEmpty() }?.toUser()
        return if (user != null) {
            jedis.del(userKey(id))
            jedis.del(usernameKey(user.username))
            jedis.srem(userIndexKey, id)
            UserResponse(msg = "User deleted")
        } else {
            UserResponse(code = 404, msg = "User not found")
        }
    }

    private fun User.toMap(): Map<String, String> = mapOf(
        "id" to id,
        "username" to username,
        "password" to password,
        "email" to email,
        "phone" to phone,
        "department" to department,
        "role" to role,
        "status" to status.toString(),
        "createdAt" to createdAt
    )

    private fun Map<String, String>.toUser(): User = User(
        id = this["id"] ?: "",
        username = this["username"] ?: "",
        password = this["password"] ?: "",
        email = this["email"] ?: "",
        phone = this["phone"] ?: "",
        department = this["department"] ?: "",
        role = this["role"] ?: "test_engineer",
        status = this["status"]?.toBoolean() ?: true,
        createdAt = this["createdAt"] ?: ""
    )
}
