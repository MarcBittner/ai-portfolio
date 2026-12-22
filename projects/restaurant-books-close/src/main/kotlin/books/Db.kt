package books

import com.zaxxer.hikari.HikariConfig
import com.zaxxer.hikari.HikariDataSource
import java.net.URI
import java.sql.Connection
import java.sql.PreparedStatement
import java.sql.ResultSet

class Db(url: String) : AutoCloseable {
    private val pool = HikariDataSource(HikariConfig().apply {
        val u = URI(url)
        val (user, password) = (u.userInfo ?: "postgres").split(":", limit = 2).let { it[0] to it.getOrElse(1) { "" } }
        jdbcUrl = "jdbc:postgresql://${u.host}:${if (u.port > 0) u.port else 5432}${u.path}"
        username = user
        this.password = password
        maximumPoolSize = 4
    })

    fun <T> tx(block: (Connection) -> T): T = pool.connection.use { c ->
        c.autoCommit = false
        try {
            block(c).also { c.commit() }
        } catch (e: Throwable) {
            c.rollback()
            throw e
        }
    }

    override fun close() = pool.close()
}

private fun PreparedStatement.bind(args: Array<out Any?>) = args.forEachIndexed { i, a -> setObject(i + 1, a) }

fun <T> Connection.query(sql: String, vararg args: Any?, row: (ResultSet) -> T): List<T> =
    prepareStatement(sql).use { s ->
        s.bind(args)
        s.executeQuery().use { r -> buildList { while (r.next()) add(row(r)) } }
    }

fun Connection.exec(sql: String, vararg args: Any?): Int = prepareStatement(sql).use { s ->
    s.bind(args)
    s.executeUpdate()
}
