package books

import com.fasterxml.jackson.core.JacksonException
import io.ktor.http.ContentType
import io.ktor.http.HttpStatusCode
import io.ktor.serialization.jackson.jackson
import io.ktor.server.application.Application
import io.ktor.server.application.call
import io.ktor.server.application.install
import io.ktor.server.engine.embeddedServer
import io.ktor.server.http.content.staticFiles
import io.ktor.server.netty.Netty
import io.ktor.server.plugins.BadRequestException
import io.ktor.server.plugins.contentnegotiation.ContentNegotiation
import io.ktor.server.plugins.statuspages.StatusPages
import io.ktor.server.request.receive
import io.ktor.server.response.respond
import io.ktor.server.response.respondText
import io.ktor.server.routing.get
import io.ktor.server.routing.post
import io.ktor.server.routing.routing
import java.io.File

data class Decision(val action: String, val account: String? = null)

data class Batch(val records: List<Feed>)

fun Application.api(books: Books, webDir: File) {
    install(ContentNegotiation) { jackson() }
    install(StatusPages) {
        exception<Refused> { call, e -> call.respond(HttpStatusCode.fromValue(e.status), mapOf("error" to e.message)) }
        exception<BadRequestException> { call, _ -> call.respond(HttpStatusCode.BadRequest, mapOf("error" to "The request body is not valid.")) }
        exception<JacksonException> { call, _ -> call.respond(HttpStatusCode.BadRequest, mapOf("error" to "The request body is not valid.")) }
    }
    routing {
        get("/health") { call.respondText("""{"status":"ok"}""", ContentType.Application.Json) }
        get("/api/state") { call.respond(books.state()) }
        post("/api/reset") {
            books.reset()
            call.respond(books.state())
        }
        post("/api/feeds") {
            val batch = call.receive<Batch>()
            if (batch.records.size > 200) throw Refused("Send at most 200 records at a time.")
            call.respond(books.deliver(batch.records))
        }
        post("/api/feeds/replay") { call.respond(books.deliver(Sample.firstDelivery.shuffled())) }
        post("/api/feeds/late-deposit") { call.respond(books.deliver(listOf(Sample.lateDeposit))) }
        post("/api/exceptions/{id}") {
            val id = call.parameters["id"]?.toLongOrNull() ?: throw Refused("Unknown item.", 404)
            val d = call.receive<Decision>()
            books.decide(id, d.action, d.account)
            call.respond(books.state())
        }
        post("/api/close") {
            books.close()
            call.respond(books.state())
        }
        post("/api/ledger/entries") {
            val request = call.receive<EntryRequest>()
            if (request.lines.size > 20 || request.memo.length > 200 || request.sourceRef.length > 80 || request.source.length > 40) {
                throw Refused("The entry is too large.")
            }
            if (request.source.startsWith("feed:")) throw Refused("Sources starting with feed: are reserved for the feeds.")
            val posted = books.post(request)
            call.respond(if (posted.replay) HttpStatusCode.OK else HttpStatusCode.Created, posted)
        }
        staticFiles("/", webDir)
    }
}

fun main() {
    val books = Books(Db(System.getenv("DATABASE_URL") ?: error("DATABASE_URL is not set")))
    books.migrate()
    if (books.isEmpty()) books.reset()
    val port = System.getenv("PORT")?.toInt() ?: 8080
    embeddedServer(Netty, port = port, host = "0.0.0.0") { api(books, File(System.getenv("WEB_DIST") ?: "web/dist")) }.start(wait = true)
}
