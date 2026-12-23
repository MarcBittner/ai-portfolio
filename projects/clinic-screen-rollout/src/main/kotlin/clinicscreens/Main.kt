package clinicscreens

import com.fasterxml.jackson.module.kotlin.jacksonObjectMapper
import com.sun.net.httpserver.HttpExchange
import com.sun.net.httpserver.HttpServer
import java.net.InetSocketAddress
import java.util.concurrent.Executors

private val json = jacksonObjectMapper()

class Console {
    private var fleet = seedFleet()
    private var rollout: Rollout? = null

    @Synchronized fun reset() {
        fleet = seedFleet()
        rollout = null
    }

    @Synchronized fun start(version: String, labHasEveryAndroid: Boolean) {
        val release = requireNotNull(RELEASES.find { it.version == version }) { "Unknown release" }
        fleet = seedFleet()
        rollout = Rollout(fleet, release, labHasEveryAndroid)
    }

    private fun active() = checkNotNull(rollout) { "Start a release first" }

    @Synchronized fun step() = active().step()
    @Synchronized fun run() = active().runToDecision()
    @Synchronized fun approve() = active().approve()

    @Synchronized fun incident(): Incident {
        val r = active()
        check(r.status == Status.HALTED) { "No release is halted" }
        val failures = r.rings[r.ringIndex].devices.mapNotNull { d ->
            r.agents[d.id]?.events?.find { "crashed" in it.text }
        }
        val cause = failures.first().text.substringBefore(". Restored")
        return Incident(r.release.version, failures.size, r.rings[r.ringIndex].name, cause)
    }

    private fun preflight(release: Release) = mapOf(
        "version" to release.version,
        "title" to release.title,
        "sizeMb" to release.sizeMb,
        "minAndroid" to release.minAndroid,
        "ready" to fleet.count { it.androidVersion >= release.minAndroid && it.freeStorageMb >= release.sizeMb * 2 },
        "tooOld" to fleet.count { it.androidVersion < release.minAndroid },
        "lowStorage" to fleet.count { it.androidVersion >= release.minAndroid && it.freeStorageMb < release.sizeMb * 2 },
    )

    @Synchronized fun state(): Map<String, Any?> {
        val r = rollout
        return mapOf(
            "installed" to INSTALLED,
            "releases" to RELEASES.map(::preflight),
            "rollout" to r?.let {
                mapOf(
                    "version" to it.release.version,
                    "status" to it.status,
                    "minute" to it.minute,
                    "ringIndex" to it.ringIndex,
                    "haltReason" to it.haltReason,
                    "failureLimit" to FAILURE_LIMIT_PERCENT,
                    "rings" to it.rings.mapIndexed { i, ring ->
                        mapOf("name" to ring.name, "size" to ring.devices.size, "gate" to it.gate(i))
                    },
                )
            },
            "devices" to fleet.map { d ->
                val a = r?.agents?.get(d.id)
                mapOf(
                    "id" to d.id, "clinic" to d.clinic, "kind" to d.kind.label, "android" to d.androidVersion,
                    "version" to d.installed, "freeMb" to d.freeStorageMb, "phase" to a?.phase,
                    "events" to (a?.events ?: emptyList<Event>()),
                )
            },
        )
    }
}

private fun HttpExchange.reply(code: Int, type: String, body: ByteArray) {
    responseHeaders.add("content-type", type)
    responseHeaders.add("cache-control", "no-store")
    sendResponseHeaders(code, body.size.toLong())
    responseBody.use { it.write(body) }
}

private fun HttpExchange.send(value: Any, code: Int = 200) = reply(code, "application/json", json.writeValueAsBytes(value))

private val ASSETS = mapOf("/" to ("index.html" to "text/html"), "/app.js" to ("app.js" to "text/javascript"), "/app.css" to ("app.css" to "text/css"))

fun server(port: Int, console: Console = Console()): HttpServer {
    val http = HttpServer.create(InetSocketAddress(port), 0)
    http.executor = Executors.newFixedThreadPool(8)
    http.createContext("/") { x ->
        try {
            route(x, console)
        } catch (e: IllegalStateException) {
            x.send(mapOf("error" to e.message), 409)
        } catch (e: IllegalArgumentException) {
            x.send(mapOf("error" to e.message), 400)
        }
    }
    return http
}

private fun route(x: HttpExchange, console: Console) {
    val path = x.requestURI.path
    if (x.requestMethod == "GET") {
        if (path == "/health") return x.send(mapOf("status" to "ok"))
        if (path == "/api/state") return x.send(console.state())
        val (file, type) = ASSETS[path] ?: return x.send(mapOf("error" to "not found"), 404)
        val bytes = Console::class.java.getResourceAsStream("/static/$file")?.readBytes()
            ?: return x.send(mapOf("error" to "web build missing"), 404)
        return x.reply(200, "$type; charset=utf-8", bytes)
    }
    // A JSON content type forces a CORS preflight, so other sites cannot drive the console.
    if (x.requestHeaders.getFirst("content-type")?.startsWith("application/json") != true) {
        return x.send(mapOf("error" to "send application/json"), 415)
    }
    val raw = x.requestBody.readNBytes(1024)
    val body = if (raw.isEmpty()) json.createObjectNode() else json.readTree(raw)
    when (path) {
        "/api/start" -> console.start(body.path("version").asText(), body.path("labHasEveryAndroid").asBoolean(true))
        "/api/step" -> console.step()
        "/api/run" -> console.run()
        "/api/approve" -> console.approve()
        "/api/reset" -> console.reset()
        "/api/note" -> return x.send(incidentNote(console.incident()))
        else -> return x.send(mapOf("error" to "not found"), 404)
    }
    x.send(console.state())
}

fun main() {
    val port = System.getenv("PORT")?.toInt() ?: 8080
    server(port).start()
    println("clinic-screen-rollout on :$port")
}
