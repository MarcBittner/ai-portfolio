package orch

import com.fasterxml.jackson.module.kotlin.jacksonObjectMapper
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFalse
import kotlin.test.assertNotNull
import kotlin.test.assertTrue

class OrchTest {
    private val mapper = jacksonObjectMapper()

    @Test
    fun evalSuitesAllPass() {
        for (row in runEval(mapper)) assertEquals(row.cases, row.passed, "${row.suite}: ${row.failures}")
    }

    @Test
    fun replayAbsorbsDuplicateAndReleasesHeld() {
        val ing = Ingest()
        val res = ing.run()
        assertEquals(1, res.counts["duplicate-absorbed"])
        assertEquals(1, res.counts["held"])
        assertEquals(1, res.counts["released"])
        assertEquals("open", res.breaker["bankway"])
        assertEquals(listOf("call-3"), res.deadLetters)
        assertEquals(1, res.counts["short-circuited"])
    }

    @Test
    fun injectedMemoNeverBecomesAnAction() {
        val ing = Ingest()
        ing.run()
        assertEquals(1, ing.quarantinedMemos.size)
        assertTrue(reconcile(ing).none { it.kind == "RELEASE_ALL" })
    }

    @Test
    fun sixDiscrepancies() {
        val ing = Ingest().also { it.run() }
        assertEquals(6, reconcile(ing).size)
    }

    @Test
    fun badModelAnswerIsReplacedAndLabelled() {
        val ing = Ingest().also { it.run() }
        val d = reconcile(ing).first { it.kind == "DUPLICATE_CHARGE" }
        val llm = Llm { _, _, _, _ -> LlmReply("{\"action\":\"REFUND_REQUEST\",\"amount\":1820000,\"reason\":\"x\"}", "fallback", "small model") }
        val p = Proposer(llm, mapper).propose(d, "model", "t", "P1")
        assertEquals("rejected", p.verdict)
        assertEquals("fallback", p.tier)
        assertEquals(910000L, p.replacedBy?.amount)
    }

    @Test
    fun goodModelAnswerIsAccepted() {
        val ing = Ingest().also { it.run() }
        val d = reconcile(ing).first { it.kind == "DUPLICATE_CHARGE" }
        val llm = Llm { _, _, _, _ -> LlmReply("Sure: {\"action\":\"REFUND_REQUEST\",\"amount\":910000,\"reason\":\"overcharge\"}", "free", "") }
        assertEquals("accepted", Proposer(llm, mapper).propose(d, "model", "t", "P1").verdict)
    }

    @Test
    fun gatewayDownFallsBackToRules() {
        val p = Planner({ _, _, _, _ -> null }, mapper).plan("Hire an employee in Germany starting 2027-02-01 at 6,500 EUR a month", "t")
        assertTrue(p.ok)
        assertEquals("offline rules", p.source)
        assertTrue(p.problems.any { it.contains("did not answer") })
        assertEquals(650000L / 100, p.monthly)
    }

    @Test
    fun modelPlanThatContradictsTheTextIsRejected() {
        val llm = Llm { _, _, _, _ -> LlmReply("{\"country\":\"FR\",\"workerType\":\"employee\",\"startDate\":\"2027-02-01\",\"monthly\":6500,\"currency\":\"EUR\"}", "free", "") }
        val p = Planner(llm, mapper).plan("Hire an employee in Germany starting 2027-02-01 at 6,500 EUR a month", "t")
        assertEquals("DE", p.country)
        assertTrue(p.problems.any { it.contains("country FR") })
    }

    @Test
    fun contractorInGermanyGetsReviewGate() {
        val p = Planner({ _, _, _, _ -> null }, mapper).plan("Onboard a contractor in Germany from 2027-03-01 at 8,000 EUR monthly", "t", false)
        assertNotNull(p.steps.firstOrNull { it.gate?.contains("contractor status") == true })
        assertFalse(p.steps.any { it.provider == "payrolla" })
    }

    @Test
    fun auditChainDetectsNothingWhenIntact() {
        val a = Audit()
        a.add("one"); a.add("two")
        assertTrue(a.intact())
        assertEquals(a.all()[0].hash, a.all()[1].prev)
    }
}
