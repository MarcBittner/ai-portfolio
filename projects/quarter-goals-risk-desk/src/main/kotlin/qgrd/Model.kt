package qgrd

import com.fasterxml.jackson.databind.ObjectMapper
import java.net.URI
import java.net.http.HttpClient
import java.net.http.HttpRequest
import java.net.http.HttpResponse
import java.time.Duration

class Reply(val text: String, val label: String)

private val NUMBER = Regex("\\d+(?:\\.\\d+)?")

fun inventedNumbers(reply: String, facts: String): List<String> {
    val known = NUMBER.findAll(facts).map { it.value }.toSet()
    return NUMBER.findAll(reply).map { it.value }.filter { it !in known }.toList()
}

class Model(private val url: String = System.getenv("LLM_GATEWAY_URL") ?: "") {
    private val json = ObjectMapper()
    private val http = HttpClient.newBuilder().version(HttpClient.Version.HTTP_1_1).connectTimeout(Duration.ofSeconds(5)).build()

    fun ask(system: String, prompt: String, maxTokens: Int): Reply? {
        if (url.isBlank()) return null
        return try {
            val body = json.writeValueAsString(
                mapOf(
                    "max_tokens" to maxTokens,
                    "messages" to listOf(mapOf("role" to "system", "content" to system), mapOf("role" to "user", "content" to prompt)),
                ),
            )
            val req = HttpRequest.newBuilder(URI.create(url.trimEnd('/') + "/v1/chat/completions"))
                .timeout(Duration.ofSeconds(90)).header("content-type", "application/json")
                .POST(HttpRequest.BodyPublishers.ofString(body)).build()
            var r = http.send(req, HttpResponse.BodyHandlers.ofString())
            var tries = 0
            while (tries++ < 2 && r.statusCode() == 429) {
                Thread.sleep(10_000)
                r = http.send(req, HttpResponse.BodyHandlers.ofString())
            }
            if (r.statusCode() != 200) return null
            val d = json.readTree(r.body())
            val tier = d.path("x_tier").asText("")
            val text = d.path("choices").path(0).path("message").path("content").asText("").trim()
            if (tier == "offline" || text.isEmpty()) null else Reply(text, d.path("x_label").asText(tier))
        } catch (e: Exception) {
            null
        }
    }
}
