package apigate

import com.google.gson.GsonBuilder
import com.google.gson.JsonObject
import com.google.gson.JsonParser
import com.sun.net.httpserver.HttpExchange
import com.sun.net.httpserver.HttpServer
import java.net.InetSocketAddress
import java.util.concurrent.ExecutionException
import java.util.concurrent.LinkedBlockingQueue
import java.util.concurrent.RejectedExecutionException
import java.util.concurrent.ThreadPoolExecutor
import java.util.concurrent.TimeUnit
import java.util.concurrent.TimeoutException

private const val MAX_BODY = 400_000
private const val MAX_FILES = 60
private val gson = GsonBuilder().disableHtmlEscaping().create()
private val types = mapOf("html" to "text/html; charset=utf-8", "js" to "text/javascript; charset=utf-8", "css" to "text/css; charset=utf-8", "svg" to "image/svg+xml")

private class Refused(val status: Int, message: String) : Exception(message)

/** Keeps nothing between requests: the browser holds the change and sends it along each time. */
class WebApp(private val model: ModelFix) {
    // Parsing runs beside the request threads, so that a file that takes too long ends in an answer. The deep stack is for nested Java.
    private val work = ThreadPoolExecutor(2, 2, 1, TimeUnit.MINUTES, LinkedBlockingQueue(24)) { r -> Thread(null, r, "gate", 16L shl 20).apply { isDaemon = true } }

    fun start(port: Int): HttpServer {
        val server = HttpServer.create(InetSocketAddress(port), 64)
        server.executor = ThreadPoolExecutor(16, 16, 1, TimeUnit.MINUTES, LinkedBlockingQueue(64)) { r -> Thread(r, "http").apply { isDaemon = true } }
        server.createContext("/") { x -> x.use { handle(it) } }
        server.start()
        return server
    }

    private fun handle(x: HttpExchange) {
        try {
            val path = x.requestURI.path
            val get = x.requestMethod == "GET" || x.requestMethod == "HEAD"
            when (path) {
                "/health" -> send(x, 200, "text/plain; charset=utf-8", "ok".toByteArray())
                "/api/sample" -> { if (!get) throw Refused(405, "Use GET here."); json(x, 200, mapOf("files" to Sample.files, "base" to Base.all, "model" to model.available)) }
                "/api/check" -> { val (body, files) = change(x); json(x, 200, view(run(10) { check(files, debug(body)) })) }
                "/api/fix" -> {
                    val (body, files) = change(x)
                    val id = body["finding"]?.takeIf { it.isJsonPrimitive }?.asString ?: throw Refused(422, "Name the fault to fix.")
                    json(x, 200, run(40) { propose(files, id, debug(body), model) })
                }
                "/api/patch" -> { val (body, files) = change(x); val before = files(body, "before"); json(x, 200, mapOf("patch" to run(10) { Diff.patch(before, files) })) }
                else -> if (path.startsWith("/api/")) throw Refused(404, "There is nothing at this address.") else if (!get) throw Refused(405, "Use GET here.") else page(x, path)
            }
        } catch (e: Refused) {
            json(x, e.status, mapOf("error" to e.message))
        } catch (e: java.io.IOException) {
            // The visitor went away.
        } catch (e: Exception) {
            System.err.println("request failed: ${e.javaClass.name}")
            json(x, 500, mapOf("error" to "Something went wrong here. Your files are still in the page."))
        }
    }

    private fun view(r: Report) = mapOf("verdict" to r.verdict, "headline" to r.headline, "buildOk" to r.buildOk, "bootOk" to r.bootOk, "service" to r.service,
        "methods" to r.methods, "holds" to r.holds, "callers" to r.callers, "cells" to r.cells, "findings" to r.findings)

    private fun <T> run(seconds: Long, job: () -> T): T {
        val f = try { work.submit(job) } catch (e: RejectedExecutionException) { throw Refused(429, "Many people are checking right now. Try again in a moment.") }
        try {
            return f.get(seconds, TimeUnit.SECONDS)
        } catch (e: TimeoutException) {
            f.cancel(true)
            throw Refused(422, "This change takes too long to read. Try fewer files.")
        } catch (e: ExecutionException) {
            when (val c = e.cause) {
                is UnreadableInput -> throw Refused(422, c.message!!)
                is StackOverflowError -> throw Refused(422, "A file is nested too deeply to read.")
                is OutOfMemoryError -> throw Refused(422, "This change is too large to read.")
                else -> throw (c as? Exception ?: e)
            }
        }
    }

    private fun debug(body: JsonObject) = body["build"]?.takeIf { it.isJsonPrimitive }?.asString == "userdebug"

    private fun change(x: HttpExchange): Pair<JsonObject, List<SourceFile>> {
        if (x.requestMethod != "POST") throw Refused(405, "Use POST here.")
        val raw = x.requestBody.readNBytes(MAX_BODY + 1)
        if (raw.size > MAX_BODY) throw Refused(413, "The files are more than ${MAX_BODY / 1000} kB together. Load only what the change touches.")
        val body = try { JsonParser.parseString(String(raw, Charsets.UTF_8)).asJsonObject } catch (e: RuntimeException) { throw Refused(422, "The request is not a JSON object.") }
        return body to files(body, "files")
    }

    private fun files(body: JsonObject, key: String): List<SourceFile> {
        val out = try {
            body[key].asJsonArray.map { it.asJsonObject }.map { SourceFile(it["path"].asString.trim(), it["text"].asString.replace("\r\n", "\n")) }
        } catch (e: RuntimeException) { throw Refused(422, "\"$key\" has to be a list of files with path and text.") }
        if (out.size > MAX_FILES) throw Refused(422, "${out.size} files are too many. The limit is $MAX_FILES.")
        out.firstOrNull { it.path.isEmpty() || it.path.length > 300 || it.path.startsWith("/") || ".." in it.path.split('/') || it.path.any { c -> c < ' ' } }?.let { throw Refused(422, "\"${it.path.take(60)}\" is not a path inside the source tree.") }
        out.groupBy { it.path }.values.firstOrNull { it.size > 1 }?.let { throw Refused(422, "${it[0].path} is there twice.") }
        return out
    }

    private fun page(x: HttpExchange, path: String) {
        val name = if (path == "/") "index.html" else path.removePrefix("/")
        val data = if (name.matches(Regex("[a-z]+\\.[a-z]+"))) WebApp::class.java.getResourceAsStream("/web/$name")?.use { it.readBytes() } else null
        if (data == null) return send(x, 404, types.getValue("html"), WebApp::class.java.getResourceAsStream("/web/missing.html")!!.use { it.readBytes() })
        send(x, 200, types[name.substringAfterLast('.')] ?: "application/octet-stream", data)
    }

    private fun json(x: HttpExchange, status: Int, value: Any) = send(x, status, "application/json; charset=utf-8", gson.toJson(value).toByteArray())

    private fun send(x: HttpExchange, status: Int, type: String, data: ByteArray) {
        x.responseHeaders.apply {
            set("content-type", type); set("cache-control", "no-cache"); set("x-content-type-options", "nosniff"); set("referrer-policy", "no-referrer")
            set("content-security-policy", "default-src 'self'; img-src 'self' data:; frame-ancestors 'self'; base-uri 'none'; form-action 'none'")
        }
        if (x.requestMethod == "HEAD") { x.sendResponseHeaders(status, -1); return }
        x.sendResponseHeaders(status, data.size.toLong())
        x.responseBody.write(data)
    }
}

fun main() {
    // The built-in server waits for a slow sender without end unless it is told not to.
    System.setProperty("sun.net.httpserver.maxReqTime", "20")
    System.setProperty("sun.net.httpserver.maxRspTime", "60")
    val env = System.getenv()
    WebApp(ModelFix(env["LLM_GATEWAY_URL"], env["LLM_GATEWAY_KEY"], env["LLM_MODEL"])).start(env["PORT"]?.toIntOrNull() ?: 8080)
    Thread.currentThread().join()
}
