package orch

import com.fasterxml.jackson.databind.ObjectMapper
import org.springframework.http.client.SimpleClientHttpRequestFactory
import org.springframework.web.client.HttpClientErrorException
import org.springframework.web.client.RestClient

data class LlmReply(val text: String, val tier: String, val label: String)

fun interface Llm {
    fun chat(system: String, prompt: String, visitor: String, maxTokens: Int): LlmReply?
}

class GatewayLlm(private val base: String?, private val mapper: ObjectMapper) : Llm {
    private val client = RestClient.builder().requestFactory(
        SimpleClientHttpRequestFactory().apply { setConnectTimeout(5000); setReadTimeout(45000) },
    ).build()

    override fun chat(system: String, prompt: String, visitor: String, maxTokens: Int): LlmReply? {
        if (base.isNullOrBlank()) return null
        repeat(3) { attempt ->
            try {
                val body = mapOf(
                    "messages" to listOf(mapOf("role" to "system", "content" to system), mapOf("role" to "user", "content" to prompt)),
                    "max_tokens" to maxTokens,
                )
                val raw = client.post().uri(base.trimEnd('/') + "/v1/chat/completions")
                    .header("x-visitor-id", visitor).header("content-type", "application/json")
                    .body(mapper.writeValueAsString(body)).retrieve().body(String::class.java) ?: return null
                val j = mapper.readTree(raw)
                return LlmReply(
                    j.at("/choices/0/message/content").asText(""),
                    j.path("x_tier").asText("unknown"),
                    j.path("x_label").asText(""),
                )
            } catch (e: HttpClientErrorException.TooManyRequests) {
                if (attempt < 2) Thread.sleep(8000)
            } catch (e: Exception) {
                System.err.println("gateway call failed: ${e.javaClass.simpleName} ${e.message?.take(200)}")
                return null
            }
        }
        return null
    }
}

fun extractJson(mapper: ObjectMapper, text: String) = try {
    val s = text.indexOf('{')
    val e = text.lastIndexOf('}')
    if (s < 0 || e <= s) null else mapper.readTree(text.substring(s, e + 1))
} catch (ex: Exception) {
    null
}
