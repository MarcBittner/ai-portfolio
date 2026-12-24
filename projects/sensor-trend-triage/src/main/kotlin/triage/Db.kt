package triage

import java.net.URI
import java.sql.Connection
import java.sql.DriverManager
import java.util.Properties
import java.util.concurrent.ArrayBlockingQueue
import java.util.concurrent.TimeUnit

class Db(databaseUrl: String, size: Int = 4) {
    private val jdbcUrl: String
    private val props = Properties()
    private val pool = ArrayBlockingQueue<Connection>(size)

    init {
        val uri = URI(databaseUrl)
        val (user, password) = (uri.userInfo ?: "postgres:").split(":", limit = 2).let { it[0] to it.getOrElse(1) { "" } }
        jdbcUrl = "jdbc:postgresql://${uri.host}:${if (uri.port == -1) 5432 else uri.port}${uri.path}"
        props["user"] = user
        props["password"] = password
        seedIfEmpty()
        repeat(size) { pool.add(open()) }
    }

    private fun open(): Connection = DriverManager.getConnection(jdbcUrl, props).also { c ->
        c.createStatement().use {
            it.execute("SET TIME ZONE 'UTC'")
            it.execute("SET max_parallel_workers_per_gather = 0")
            it.execute("SET jit = off")
            it.execute("SET statement_timeout = '45s'")
        }
    }

    private fun seedIfEmpty() = DriverManager.getConnection(jdbcUrl, props).use { c ->
        c.createStatement().use { st ->
            st.executeQuery("SELECT to_regclass('samples_hourly') IS NOT NULL").use { it.next(); if (it.getBoolean(1)) return }
            val script = Db::class.java.getResource("/seed.sql")!!.readText()
                .lines().filterNot { it.startsWith("--") }.joinToString("\n")
            // VACUUM cannot run inside the implicit transaction of a multi-statement string.
            script.split(";").map { it.trim() }.filter { it.isNotEmpty() }.forEach { st.execute(it) }
        }
    }

    fun <T> use(block: (Connection) -> T): T = withConnection(borrow(), block)

    fun borrow(): Connection = pool.poll(20, TimeUnit.SECONDS) ?: throw Busy("every database connection is in use, try again")

    fun <T> withConnection(c: Connection, block: (Connection) -> T): T {
        var healthy = true
        try {
            return block(c)
        } catch (e: java.sql.SQLException) {
            healthy = runCatching { c.isValid(2) }.getOrDefault(false)
            throw e
        } finally {
            pool.add(if (healthy) c else open().also { runCatching { c.close() } })
        }
    }
}

class Busy(message: String) : RuntimeException(message)
