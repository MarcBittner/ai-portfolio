package clinicscreens

import com.fasterxml.jackson.module.kotlin.jacksonObjectMapper
import java.net.URI
import java.net.http.HttpClient
import java.net.http.HttpRequest
import java.net.http.HttpResponse
import java.time.Duration

data class Note(val text: String, val source: String, val checked: String)

data class Incident(val version: String, val failed: Int, val ring: String, val cause: String)

private const val SYSTEM = "You write a short status note to clinic support staff after a screen software release was stopped. " +
    "State the version number, how many devices failed (as digits), the cause, and that the devices were restored. " +
    "Do not invent patients, times or fixes. Under 60 words. Write two plain sentences, never a list of labelled fields."

private val WORDS = listOf("zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten")

fun problemWith(text: String, i: Incident): String? = when {
    Regex("(?m)^\\s*(Version|Devices failed|Group|Cause|Restored to)\\s*:").containsMatchIn(text) -> "Model draft repeated the input fields"
    i.version !in text -> "Model draft left out the version"
    !Regex("\\b(${i.failed}${WORDS.getOrNull(i.failed)?.let { "|$it" } ?: ""})\\b", RegexOption.IGNORE_CASE).containsMatchIn(text) -> "Model draft left out the number of failed devices"
    !Regex("restored|rolled back|returned", RegexOption.IGNORE_CASE).containsMatchIn(text) -> "Model draft did not say the devices were restored"
    else -> null
}

fun template(i: Incident) =
    "Release ${i.version} is stopped. ${i.failed} device(s) in ${i.ring} failed: ${i.cause}. " +
        "Every updated device was restored to $INSTALLED. No clinic action is needed."

fun incidentNote(i: Incident, chat: (String, String) -> Pair<String, String> = ::gateway): Note {
    val prompt = "Turn these facts into two sentences. Release ${i.version} was stopped because ${i.failed} device(s) in the group ${i.ring} failed " +
        "with this error: ${i.cause}. All updated devices were restored to version $INSTALLED."
    val reason = try {
        val (text, label) = chat(SYSTEM, prompt)
        problemWith(text, i) ?: return Note(text, label, "Has the version, the failed count and the restore")
    } catch (e: Exception) {
        "Model unavailable"
    }
    return Note(template(i), "Standard template (no model)", reason)
}

private val json = jacksonObjectMapper()

fun gateway(system: String, prompt: String): Pair<String, String> {
    val base = System.getenv("LLM_GATEWAY_URL")?.trimEnd('/') ?: error("no gateway configured")
    val body = mapOf(
        "messages" to listOf(mapOf("role" to "system", "content" to system), mapOf("role" to "user", "content" to prompt)),
        "max_tokens" to 160,
    )
    val request = HttpRequest.newBuilder(URI("$base/v1/chat/completions"))
        .timeout(Duration.ofSeconds(30))
        .header("content-type", "application/json")
        .header("user-agent", "clinic-screen-rollout")
        .POST(HttpRequest.BodyPublishers.ofString(json.writeValueAsString(body)))
        .build()
    val response = HttpClient.newHttpClient().send(request, HttpResponse.BodyHandlers.ofString())
    check(response.statusCode() == 200) { "gateway answered ${response.statusCode()}" }
    val d = json.readTree(response.body())
    check(d.path("x_tier").asText() != "offline") { "no model available" }
    val label = d.path("x_label").asText().ifEmpty { d.path("x_tier").asText().ifEmpty { "Language model" } }
    return d.path("choices").path(0).path("message").path("content").asText().trim() to label
}
