package lister

import com.fasterxml.jackson.module.kotlin.jacksonObjectMapper
import com.fasterxml.jackson.module.kotlin.readValue
import com.sun.net.httpserver.HttpExchange
import com.sun.net.httpserver.HttpServer
import java.net.InetSocketAddress
import java.net.URLDecoder
import java.util.concurrent.Executors

val decisions = listOf(
    mapOf("title" to "Every query is scoped by partner", "why" to "The partner id comes from the API key and is part of each SQL statement, so a wrong id returns 404 instead of leaking a row. Filtering in code after the read would make one forgotten call a data leak."),
    mapOf("title" to "Optimistic locking, not row locks", "why" to "Property managers edit in a browser for minutes. A version column plus UPDATE ... WHERE version = ? gives a clear 409 to the second editor and holds no lock while a person types."),
    mapOf("title" to "One listing per unit, status as a small state machine", "why" to "Publishing, pausing and renting are named actions with allowed source states, each writing an event row. The table of transitions is data, so a review can read it in one place."),
    mapOf("title" to "Two levels of validation", "why" to "A draft may be half-filled; publishing enforces the rules a renter needs. Errors name the field, so the form can mark it."),
    mapOf("title" to "Idempotent bulk import", "why" to "A partner's upload may be retried by a flaky client. The Idempotency-Key and the stored result make a replay return the same answer without creating the units twice; each bad row is rejected on its own."),
    mapOf("title" to "In-memory relational store", "why" to "The demo runs on an in-memory SQL database so it needs no setup. The schema and queries are plain SQL with foreign keys and unique constraints, so they move to a server database unchanged."),
)

class App(val svc: ListingService, val llm: Llm) {
    private val mapper = jacksonObjectMapper().disable(com.fasterxml.jackson.databind.DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES)
    private val route = Regex("^/api/listings/(\\d+)(?:/(events|publish|pause|rent|reopen))?$")

    private fun query(x: HttpExchange): Map<String, String> = (x.requestURI.rawQuery ?: "").split("&").filter { it.contains("=") }.associate {
        URLDecoder.decode(it.substringBefore("="), "UTF-8") to URLDecoder.decode(it.substringAfter("="), "UTF-8")
    }

    private fun send(x: HttpExchange, status: Int, body: Any, type: String = "application/json") {
        val bytes = if (body is ByteArray) body else mapper.writeValueAsBytes(body)
        x.responseHeaders.add("content-type", type)
        x.sendResponseHeaders(status, if (bytes.isEmpty()) -1 else bytes.size.toLong())
        if (bytes.isNotEmpty()) x.responseBody.use { it.write(bytes) } else x.close()
    }

    private fun version(x: HttpExchange): Int {
        val v = x.requestHeaders.getFirst("If-Match")?.trim('"')?.toIntOrNull()
            ?: throw Invalid(listOf(FieldError("If-Match", "send the version you read")))
        return v
    }

    private fun bodyText(x: HttpExchange) = String(x.requestBody.readNBytes(300_000))

    fun handle(x: HttpExchange) {
        try {
            val path = x.requestURI.path
            val m = x.requestMethod
            when {
                path == "/health" -> send(x, 200, mapOf("ok" to true))
                path == "/api/partners" && m == "GET" -> send(x, 200, svc.partners())
                path == "/api/decisions" && m == "GET" -> send(x, 200, decisions)
                path == "/api/review/cases" && m == "GET" -> send(x, 200, Review.cases.map { mapOf("id" to it.id, "title" to it.title, "prompt" to it.prompt, "diff" to it.diff) })
                path == "/api/review" && m == "POST" -> send(x, 200, review(x))
                path.startsWith("/api/") -> {
                    val p = svc.partnerByKey(x.requestHeaders.getFirst("X-Api-Key"))
                    api(x, p, path, m)
                }
                else -> static(x, path)
            }
        } catch (e: ApiError) {
            send(x, e.status, mapOf("error" to e.message, "errors" to e.errors))
        } catch (e: com.fasterxml.jackson.core.JsonProcessingException) {
            send(x, 400, mapOf("error" to "body is not valid JSON", "errors" to emptyList<FieldError>()))
        } catch (e: Exception) {
            System.err.println("500 ${e.javaClass.simpleName}")
            send(x, 500, mapOf("error" to "internal error", "errors" to emptyList<FieldError>()))
        }
    }

    private fun api(x: HttpExchange, p: Partner, path: String, m: String) {
        val q = query(x)
        when {
            path == "/api/me" && m == "GET" -> send(x, 200, p)
            path == "/api/properties" && m == "GET" -> send(x, 200, svc.properties(p.id))
            path == "/api/properties" && m == "POST" -> send(x, 201, svc.createProperty(p.id, mapper.readValue(bodyText(x))))
            path == "/api/listings" && m == "GET" ->
                send(x, 200, svc.list(p.id, q["status"], q["q"], q["propertyId"]?.toLongOrNull(), q["page"]?.toIntOrNull() ?: 0, q["size"]?.toIntOrNull() ?: 10))
            path == "/api/listings" && m == "POST" -> send(x, 201, svc.create(p, mapper.readValue(bodyText(x))))
            path == "/api/listings/import" && m == "POST" ->
                send(x, 200, svc.importCsv(p, x.requestHeaders.getFirst("Idempotency-Key") ?: "", bodyText(x)))
            else -> {
                val r = route.matchEntire(path) ?: throw NotFound()
                val id = r.groupValues[1].toLong()
                when (val sub = r.groupValues[2]) {
                    "" -> when (m) {
                        "GET" -> send(x, 200, svc.get(p.id, id))
                        "PUT" -> send(x, 200, svc.update(p, id, mapper.readValue(bodyText(x)), version(x)))
                        else -> throw NotFound()
                    }
                    "events" -> if (m == "GET") send(x, 200, svc.events(p.id, id)) else throw NotFound()
                    else -> if (m == "POST") send(x, 200, svc.transition(p, id, sub, version(x))) else throw NotFound()
                }
            }
        }
    }

    private fun review(x: HttpExchange): ReviewResult {
        val id = mapper.readTree(bodyText(x)).path("caseId").asText("")
        val c = Review.cases.firstOrNull { it.id == id } ?: throw NotFound("unknown case")
        val findings = Review.check(c.diff)
        val visitor = x.requestHeaders.getFirst("x-forwarded-for")?.substringBefore(',')?.trim() ?: x.remoteAddress.address.hostAddress
        val ask = "Feature request: ${c.prompt}\nAutomated findings: " + (findings.joinToString("; ") { "${it.rule}: ${it.message}" }.ifEmpty { "none" }) +
            "\nIn two sentences, tell the author what to fix first, or say the change is ready."
        val reply = llm.chat("You are a careful code reviewer for a Kotlin REST service. Answer in plain sentences, no lists.", ask, visitor, 90)
        return ReviewResult(c.id, findings, Review.verdict(findings), reply?.text, reply?.tier ?: "none: fixed rules only")
    }

    private fun static(x: HttpExchange, path: String) {
        val name = if (path == "/" || path.isEmpty()) "index.html" else path.trimStart('/')
        if (name.contains("..") || !Regex("[A-Za-z0-9_./-]+").matches(name)) return send(x, 404, mapOf("error" to "not found"))
        val res = App::class.java.getResourceAsStream("/static/$name") ?: return send(x, 404, mapOf("error" to "not found"))
        val type = when (name.substringAfterLast('.')) { "html" -> "text/html; charset=utf-8"; "js" -> "text/javascript"; "css" -> "text/css"; else -> "application/octet-stream" }
        send(x, 200, res.use { it.readBytes() }, type)
    }
}

fun main() {
    val db = Db().also { it.init() }
    val app = App(ListingService(db), GatewayLlm(System.getenv("LLM_GATEWAY_URL")))
    val port = System.getenv("PORT")?.toIntOrNull() ?: 8080
    val server = HttpServer.create(InetSocketAddress(port), 0)
    server.createContext("/") { app.handle(it) }
    server.executor = Executors.newFixedThreadPool(6)
    server.start()
    println("listening on $port")
}
