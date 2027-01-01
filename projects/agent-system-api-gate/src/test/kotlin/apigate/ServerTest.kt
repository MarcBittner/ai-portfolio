package apigate

import com.google.gson.Gson
import com.google.gson.JsonObject
import com.google.gson.JsonParser
import java.net.URI
import java.net.http.HttpClient
import java.net.http.HttpRequest
import java.net.http.HttpResponse
import kotlin.test.*

class ServerTest {
    private val server = WebApp(ModelFix(null, null, null)).start(0)
    private val client = HttpClient.newHttpClient()
    @AfterTest fun stop() = server.stop(0)

    private fun send(path: String, body: String? = null): HttpResponse<String> = client.send(
        HttpRequest.newBuilder(URI.create("http://127.0.0.1:${server.address.port}$path")).apply { if (body != null) POST(HttpRequest.BodyPublishers.ofString(body)) }.build(),
        HttpResponse.BodyHandlers.ofString())
    private fun body(files: List<SourceFile>, build: String = "user") = Gson().toJson(mapOf("files" to files, "build" to build))
    private fun json(r: HttpResponse<String>): JsonObject = JsonParser.parseString(r.body()).asJsonObject

    @Test fun `the page, its parts and health answer, other files of the app do not`() {
        for (p in listOf("/health", "/", "/app.js", "/style.css", "/icon.svg", "/api/sample")) assertEquals(200, send(p).statusCode(), p)
        for (p in listOf("/sample-index.txt", "/web/app.js", "/..%2fsample-index.txt", "/base/policy.te", "/api/none")) assertEquals(404, send(p).statusCode(), p)
    }

    @Test fun `one visitor's edit does not reach another`() {
        val mine = json(send("/api/check", body(emptyList())))
        val yours = json(send("/api/check", body(Sample.files)))
        assertEquals("Nothing to judge yet", mine["verdict"].asString)
        assertEquals("Hold: the phone does not finish booting", yours["verdict"].asString)
    }

    @Test fun `bad requests get a sentence and never a 5xx`() {
        val twice = listOf(SourceFile("a.te", ""), SourceFile("a.te", ""))
        for ((text, status) in listOf("" to 422, "[]" to 422, "{}" to 422, "x".repeat(400_001) to 413, body(twice) to 422, body(listOf(SourceFile("../a.te", ""))) to 422,
            body(List(61) { SourceFile("$it.te", "") }) to 422, body(listOf(SourceFile("a.te", "allow"))) to 422,
            body(listOf(SourceFile("A.java", "class A { int x = " + "(".repeat(5000) + "1" + ")".repeat(5000) + "; }"))) to 422)) {
            val r = send("/api/check", text)
            assertEquals(status, r.statusCode(), r.body())
            assertTrue(json(r)["error"].asString.length > 10)
        }
        assertEquals(405, send("/api/check").statusCode())
    }

    @Test fun `without a model the fix comes from a rule and says so`() {
        val fix = json(send("/api/fix", Gson().toJson(mapOf("files" to Sample.files, "build" to "user", "finding" to "wide-label"))))
        assertEquals("rule", fix["by"].asString)
        assertTrue("No model is set" in fix["note"].asString)
    }
}
