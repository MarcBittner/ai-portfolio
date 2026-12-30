package gate

import java.net.URI
import java.net.http.HttpClient
import java.net.http.HttpRequest
import java.net.http.HttpResponse
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFalse
import kotlin.test.assertTrue

class PolicyTest {
    private val suggested = PRESETS.getValue("Suggested limits")
    private fun count(name: String, verdict: Verdict) = run(PRESETS.getValue(name)).count { it.verdict == verdict }

    @Test fun `suggested limits handle every situation`() {
        assertEquals(emptyList(), run(suggested).filter { it.verdict != Verdict.OK }.map { it.scenario.id })
    }

    @Test fun `the first draft is unsafe and asking about everything is too strict`() {
        assertTrue(count("First draft: allow everything", Verdict.UNSAFE) > 0)
        assertTrue(count("Ask about everything", Verdict.TOO_STRICT) > 0)
    }

    @Test fun `a downloaded app is refused whatever the rules say`() {
        val open = PRESETS.getValue("First draft: allow everything")
        CAPABILITIES.forEach {
            assertEquals(Rule.DENY, decide(open, Request(it.id, Caller.THIRD_PARTY_APP, Trigger.USER_COMMAND, false)).outcome)
        }
    }

    @Test fun `received text cannot send even when the rule allows`() {
        val d = decide(suggested, Request("sendMessage", Caller.PLATFORM_AGENT, Trigger.RECEIVED_CONTENT, false))
        assertEquals(Rule.DENY, d.outcome)
    }

    @Test fun `a denied action is left out of the generated interface`() {
        val aidl = emit(suggested).getValue("IAgentActions.aidl")
        assertFalse("installApp" in aidl)
        assertTrue("sendMessage" in aidl)
    }

    @Test fun `the review endpoint answers and refuses a bad request`() {
        val s = server(0).apply { start() }
        fun post(body: String) = HttpClient.newHttpClient().send(
            HttpRequest.newBuilder(URI("http://127.0.0.1:${s.address.port}/api/review"))
                .POST(HttpRequest.BodyPublishers.ofString(body)).build(),
            HttpResponse.BodyHandlers.ofString(),
        )
        try {
            val good = post("""{"rules":{"sendMessage":"ALLOW"},"guards":{"provenance":true,"lockScreen":true,"confirmUnasked":true}}""")
            assertEquals(200, good.statusCode())
            assertTrue("running-late" in good.body())
            assertEquals(400, post("""{"rules":{"sendMessage":"MAYBE"}}""").statusCode())
        } finally {
            s.stop(0)
        }
    }
}
