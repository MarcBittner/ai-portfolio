package triage

import com.sun.net.httpserver.HttpExchange
import com.sun.net.httpserver.HttpServer
import java.net.InetSocketAddress
import java.net.URI
import java.util.concurrent.ConcurrentHashMap
import java.util.concurrent.Executors
import java.util.concurrent.Semaphore

private const val JSON = "application/json; charset=utf-8"

class Api(private val db: Db) {
    private val oneLoadTest = Semaphore(1)
    private val lastLoad = ConcurrentHashMap<Pair<String, Version>, LoadResult>()

    private fun cases() = CASES.map {
        mapOf(
            "id" to it.id, "title" to it.title, "complaint" to it.complaint, "useCase" to it.useCase,
            "slaMs" to it.slaMs, "days" to it.days, "sensors" to it.sensors,
            "maxPages" to it.budget.maxPages, "maxRows" to it.budget.maxRows,
            "cause" to it.cause, "fix" to it.fix,
        )
    }

    private fun sensors() = db.use { c ->
        c.createStatement().use { st ->
            st.executeQuery("SELECT id, name, unit FROM sensors ORDER BY id").use { rs ->
                buildList { while (rs.next()) add(mapOf("id" to rs.getInt(1), "name" to rs.getString(2), "unit" to rs.getString(3))) }
            }
        }
    }

    private fun run(case: Case, version: Version): String {
        val r = runCase(db, case, version)
        val plan = explain(db, case, version)
        val meta = Json.write(
            mapOf(
                "sql" to case.sql(version),
                "totalMs" to r.totalMs,
                "spans" to r.spans.map { mapOf("name" to it.name, "startMs" to it.startMs, "ms" to it.ms) },
                "rowsFromDb" to r.rowsFromDb, "pointsDrawn" to r.points.size, "allocatedKb" to r.allocatedKb,
                "pages" to plan.pages, "rowsRemovedByFilter" to plan.rowsRemovedByFilter, "fullScan" to plan.fullScan,
                "plan" to plan.text,
                "withinBudget" to Measured(plan, r, null).within(case.budget),
            ),
        )
        return meta.dropLast(1) + ",\"points\":" + r.body + "}"
    }

    private fun load(case: Case, version: Version, target: Int): String {
        if (!oneLoadTest.tryAcquire()) throw Busy("another visitor's load test is running, try again in a few seconds")
        try {
            val r = loadTest(db, case, version, target)
            lastLoad[case.id to version] = r
            return Json.write(
                mapOf(
                    "requests" to REQUESTS, "concurrency" to CONCURRENCY, "p50" to r.p50, "p95" to r.p95, "p99" to r.p99,
                    "max" to r.max, "wallMs" to r.wallMs, "targetMs" to r.targetMs, "met" to r.met,
                ),
            )
        } finally {
            oneLoadTest.release()
        }
    }

    private fun note(case: Case): String {
        fun measure(v: Version) = Measured(explain(db, case, v), runCase(db, case, v), lastLoad[case.id to v])
        return Json.write(mapOf("note" to teamNote(case, measure(Version.CURRENT), measure(Version.FIXED))))
    }

    fun route(method: String, uri: URI): Triple<Int, String, String> {
        val path = uri.path
        val query = (uri.query ?: "").split('&').filter { '=' in it }.associate { it.substringBefore('=') to it.substringAfter('=') }
        if (path == "/health") {
            db.use { c -> c.createStatement().use { it.execute("SELECT 1") } }
            return Triple(200, JSON, """{"status":"ok"}""")
        }
        if (path == "/" || path == "/index.html") {
            return Triple(200, "text/html; charset=utf-8", Api::class.java.getResource("/index.html")!!.readText())
        }
        if (path == "/api/cases") return Triple(200, JSON, Json.write(mapOf("cases" to cases(), "sensors" to sensors())))
        val parts = path.removePrefix("/api/cases/").split('/')
        val case = if (path.startsWith("/api/cases/") && parts.size == 2) caseById(parts[0]) else null
        case ?: return Triple(404, JSON, """{"error":"not found"}""")
        val version = Version.of(query["version"])
        return when {
            method == "GET" && parts[1] == "run" -> Triple(200, JSON, run(case, version))
            method == "GET" && parts[1] == "note" -> Triple(200, JSON, note(case))
            method == "POST" && parts[1] == "load" -> {
                val target = query["target"]?.toIntOrNull()?.takeIf { it in 1..60_000 }
                    ?: return Triple(422, JSON, """{"error":"the target must be a whole number of milliseconds from 1 to 60000"}""")
                Triple(200, JSON, load(case, version, target))
            }
            else -> Triple(404, JSON, """{"error":"not found"}""")
        }
    }

    fun handle(x: HttpExchange) {
        val (status, type, body) = try {
            route(x.requestMethod, x.requestURI)
        } catch (e: Busy) {
            Triple(409, JSON, Json.write(mapOf("error" to e.message)))
        } catch (e: Exception) {
            System.err.println("${x.requestURI}: $e")
            Triple(500, JSON, """{"error":"the request failed, try again"}""")
        }
        val bytes = body.toByteArray()
        x.responseHeaders.add("Content-Type", type)
        x.sendResponseHeaders(status, bytes.size.toLong())
        x.responseBody.use { it.write(bytes) }
    }
}

fun serve(db: Db, port: Int): HttpServer = HttpServer.create(InetSocketAddress(port), 0).apply {
    val api = Api(db)
    createContext("/", api::handle)
    executor = Executors.newFixedThreadPool(8)
    start()
}

fun main() {
    val url = System.getenv("DATABASE_URL") ?: error("set DATABASE_URL")
    val port = System.getenv("PORT")?.toInt() ?: 8080
    serve(Db(url), port)
    println("listening on $port")
}
