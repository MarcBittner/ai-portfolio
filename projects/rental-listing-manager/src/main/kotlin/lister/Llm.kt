package lister

import com.fasterxml.jackson.module.kotlin.jacksonObjectMapper
import java.net.URI
import java.net.http.HttpClient
import java.net.http.HttpRequest
import java.net.http.HttpResponse
import java.time.Duration

data class LlmReply(val text: String, val tier: String)

fun interface Llm {
    fun chat(system: String, prompt: String, visitor: String, maxTokens: Int): LlmReply?
}

class GatewayLlm(private val base: String?) : Llm {
    private val mapper = jacksonObjectMapper()
    private val http = HttpClient.newBuilder().connectTimeout(Duration.ofSeconds(5)).build()

    override fun chat(system: String, prompt: String, visitor: String, maxTokens: Int): LlmReply? {
        if (base.isNullOrBlank()) return null
        return try {
            val body = mapper.writeValueAsString(
                mapOf(
                    "messages" to listOf(mapOf("role" to "system", "content" to system), mapOf("role" to "user", "content" to prompt)),
                    "max_tokens" to maxTokens,
                ),
            )
            val req = HttpRequest.newBuilder(URI.create(base.trimEnd('/') + "/v1/chat/completions"))
                .timeout(Duration.ofSeconds(45)).header("content-type", "application/json").header("x-visitor-id", visitor)
                .POST(HttpRequest.BodyPublishers.ofString(body)).build()
            val res = http.send(req, HttpResponse.BodyHandlers.ofString())
            if (res.statusCode() != 200) return null
            val j = mapper.readTree(res.body())
            val text = j.at("/choices/0/message/content").asText("").trim()
            if (text.isEmpty()) null else LlmReply(text, j.path("x_tier").asText("unknown"))
        } catch (e: Exception) {
            System.err.println("gateway call failed: ${e.javaClass.simpleName}")
            null
        }
    }
}
