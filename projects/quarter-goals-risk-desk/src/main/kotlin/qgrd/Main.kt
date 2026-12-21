package qgrd

import com.fasterxml.jackson.databind.ObjectMapper
import com.sun.net.httpserver.HttpExchange
import com.sun.net.httpserver.HttpServer
import java.net.InetSocketAddress
import java.net.URLDecoder

private val json = ObjectMapper()

class App(private val model: Model = Model()) {
    @Volatile var plan = Seed.plan()

    fun state(): Map<String, Any?> {
        val p = plan
        return mapOf(
            "capacity" to CAPACITY,
            "engineers" to p.engineers.map { mapOf("id" to it.id, "name" to it.name, "load" to p.load(it), "onCall" to it.onCall, "reviewWait" to it.reviewWait) },
            "goals" to p.goals.map { g ->
                mapOf(
                    "id" to g.id, "title" to g.title, "confidence" to p.confidence(g), "status" to p.status(g),
                    "reasons" to p.reasons(g).map { it.second },
                    "tasks" to p.tasks.filter { it.goal == g.id }.map { t -> mapOf("title" to t.title, "days" to t.days, "owner" to (p.engineers.find { it.id == t.owner }?.name)) },
                )
            },
            "decisions" to p.decisions.map { d ->
                mapOf(
                    "id" to d.id, "goal" to d.goal, "question" to d.question, "weighIn" to d.weighIn, "chosen" to d.chosen,
                    "options" to d.options.map { mapOf("id" to it.id, "label" to it.label, "extraDays" to it.extraDays, "risk" to it.risk) },
                )
            },
            "issues" to p.issues().map { mapOf("id" to it.id, "text" to it.text) },
            "log" to p.log,
        )
    }

    @Synchronized fun brief(): Map<String, Any?> {
        val p = plan
        val facts = p.facts()
        val r = model.ask(
            "You write a three sentence weekly update for an engineering team. Use only the facts given. State numbers exactly as given and add none.",
            facts, 120,
        )
        if (r != null) {
            val bad = inventedNumbers(r.text, facts)
            if (bad.isEmpty()) return mapOf("text" to r.text, "source" to "model", "label" to "written by ${r.label}; every number checked against the plan")
            return mapOf("text" to p.brief(), "source" to "code", "label" to "the model stated numbers not in the plan (${bad.joinToString()}), so code wrote this one")
        }
        return mapOf("text" to p.brief(), "source" to "code", "label" to "written by code: no model answered")
    }

    @Synchronized fun act(path: String, q: Map<String, String>): Map<String, Any?> {
        val message = when (path) {
            "/api/decide" -> plan.decide(q["id"] ?: "", q["option"] ?: "")
            "/api/resolve" -> plan.resolve(q["id"] ?: "")
            "/api/reset" -> { plan = Seed.plan(); "Plan reset" }
            else -> "unknown action"
        }
        return state() + ("message" to message)
    }
}

fun query(raw: String?): Map<String, String> =
    (raw ?: "").split("&").filter { it.contains("=") }.associate {
        val (k, v) = it.split("=", limit = 2)
        URLDecoder.decode(k, "UTF-8") to URLDecoder.decode(v, "UTF-8")
    }

private fun send(ex: HttpExchange, code: Int, type: String, body: ByteArray) {
    ex.responseHeaders.add("content-type", type)
    ex.sendResponseHeaders(code, body.size.toLong())
    ex.responseBody.use { it.write(body) }
}

fun start(app: App, port: Int): HttpServer {
    val server = HttpServer.create(InetSocketAddress(port), 0)
    val page = App::class.java.getResourceAsStream("/static/index.html")!!.readBytes()
    server.createContext("/") { ex ->
        try {
            val path = ex.requestURI.path
            val post = ex.requestMethod == "POST"
            when {
                path == "/health" -> send(ex, 200, "application/json", "{\"status\":\"ok\"}".toByteArray())
                path == "/api/state" -> send(ex, 200, "application/json", json.writeValueAsBytes(app.state()))
                path == "/api/brief" && post -> send(ex, 200, "application/json", json.writeValueAsBytes(app.brief()))
                path.startsWith("/api/") && post ->
                    send(ex, 200, "application/json", json.writeValueAsBytes(app.act(path, query(ex.requestURI.rawQuery))))
                path == "/" || path == "/index.html" -> send(ex, 200, "text/html; charset=utf-8", page)
                else -> send(ex, 404, "text/plain", "not found".toByteArray())
            }
        } catch (e: Exception) {
            send(ex, 500, "text/plain", "error".toByteArray())
        }
    }
    server.executor = java.util.concurrent.Executors.newFixedThreadPool(4)
    server.start()
    return server
}

fun main() {
    start(App(), (System.getenv("PORT") ?: "8080").toInt())
}
