package server.model

import kotlinx.serialization.Serializable
import java.time.LocalDateTime

@Serializable
data class User(
    val id: String,
    val username: String,
    val password: String = "",
    val email: String = "",
    val phone: String = "",
    val department: String = "",
    val role: String = "test_engineer",
    val status: Boolean = true,
    val createdAt: String = LocalDateTime.now().toString()
)

@Serializable
data class UserList(
    val users: List<User> = emptyList(),
    val total: Int = 0
)

@Serializable
data class CreateUserRequest(
    val username: String? = null,
    val password: String? = null,
    val email: String = "",
    val phone: String = "",
    val department: String = "",
    val role: String = "test_engineer"
)

@Serializable
data class UserResponse(
    val code: Int = 200,
    val msg: String = "success",
    val data: User? = null
)

@Serializable
data class UserListResponse(
    val code: Int = 200,
    val msg: String = "success",
    val data: UserList = UserList()
)
