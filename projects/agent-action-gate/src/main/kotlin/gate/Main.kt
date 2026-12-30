package gate

import com.fasterxml.jackson.module.kotlin.jacksonObjectMapper
import com.fasterxml.jackson.module.kotlin.readValue
import com.sun.net.httpserver.HttpExchange
import com.sun.net.httpserver.HttpServer
import java.net.InetSocketAddress
import java.util.concurrent.Executors

private val json = jacksonObjectMapper()

data class TryBody(val policy: Policy, val request: Request)

private const val MAX_BODY = 8_192

private fun send(x: HttpExchange, status: Int, type: String, body: ByteArray) {
    x.responseHeaders.add("Content-Type", type)
    x.responseHeaders.add("Cache-Control", "no-store")
    x.sendResponseHeaders(status, body.size.toLong())
    x.responseBody.use { it.write(body) }
}

private fun sendJson(x: HttpExchange, status: Int, value: Any) =
    send(x, status, "application/json", json.writeValueAsBytes(value))

private fun body(x: HttpExchange): String {
    val bytes = x.requestBody.readNBytes(MAX_BODY + 1)
    require(bytes.size <= MAX_BODY) { "Request is too large" }
    return String(bytes)
}

private fun handle(x: HttpExchange) {
    try {
        when (val route = "${x.requestMethod} ${x.requestURI.path}") {
            "GET /health" -> sendJson(x, 200, mapOf("ok" to true))
            "GET /api/catalog" -> sendJson(x, 200, mapOf("capabilities" to CAPABILITIES, "presets" to PRESETS))
            "POST /api/review" -> {
                val policy: Policy = json.readValue(body(x))
                sendJson(x, 200, mapOf("results" to run(policy), "files" to emit(policy)))
            }
            "POST /api/decide" -> {
                val t: TryBody = json.readValue(body(x))
                sendJson(x, 200, decide(t.policy, t.request))
            }
            "GET /" -> send(x, 200, "text/html; charset=utf-8", page)
            else -> sendJson(x, 404, mapOf("error" to "No such page: $route"))
        }
    } catch (e: IllegalArgumentException) {
        sendJson(x, 400, mapOf("error" to e.message))
    } catch (e: com.fasterxml.jackson.core.JacksonException) {
        sendJson(x, 400, mapOf("error" to "Bad request: ${e.originalMessage}"))
    } finally {
        x.close()
    }
}

private val page by lazy { object {}.javaClass.getResourceAsStream("/static/index.html")!!.readBytes() }

fun server(port: Int): HttpServer = HttpServer.create(InetSocketAddress(port), 0).apply {
    createContext("/") { handle(it) }
    executor = Executors.newFixedThreadPool(4)
}

fun main() {
    server(System.getenv("PORT")?.toInt() ?: 8080).start()
}
