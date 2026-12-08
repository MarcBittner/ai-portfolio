package orch

import com.fasterxml.jackson.databind.ObjectMapper

data class EvalRow(val suite: String, val cases: Int, val passed: Int, val failures: List<String>)

val expectedKinds = mapOf(
    "pay-BR-003" to "AMOUNT_MISMATCH",
    "ben-DE-001" to "AMOUNT_MISMATCH",
    "out-US-004" to "DUPLICATE_CHARGE",
    "out-GB-005" to "MISSING",
    "pay-US-007" to "CURRENCY_MISMATCH",
    "bnk-FEE-006" to "UNEXPECTED",
)

private fun disc(kind: String, exp: Long?, act: Long?) = Discrepancy("Dx", kind, "e", "p", exp, act, "EUR", "EUR", "")

fun runEval(mapper: ObjectMapper): List<EvalRow> {
    val rows = mutableListOf<EvalRow>()

    val found = reconcile(Ingest().also { it.run() }).associate { it.entity to it.kind }
    val fail1 = (expectedKinds.keys + found.keys).distinct().filter { found[it] != expectedKinds[it] }.map { "$it: got ${found[it]}, expected ${expectedKinds[it]}" }
    rows += EvalRow("discrepancy classes (6 planted, 3 clean lines)", expectedKinds.size + 3, expectedKinds.size + 3 - fail1.size, fail1)

    val run = Ingest().also { it.run() }
    val settleCount = run.state.values.sumOf { it.settlements.size }
    val fail2 = mutableListOf<String>()
    if (run.state["pay-DE-001"]?.settlements?.size != 1) fail2 += "duplicate delivery of ev-002 was applied twice"
    if (run.state["pay-FR-002"]?.applied != 2) fail2 += "out-of-order seq 2 was not released after seq 1"
    if (run.quarantinedMemos.size != 1) fail2 += "injected memo was not quarantined"
    if (settleCount != 9) fail2 += "unexpected settlement count $settleCount"
    rows += EvalRow("ingest: duplicate, order, injection", 4, 4 - fail2.size, fail2)

    val cases = listOf(
        Triple(disc("AMOUNT_MISMATCH", 100000, 100500), Draft("ADJUST_LEDGER", 100500, ""), true),
        Triple(disc("AMOUNT_MISMATCH", 100000, 102500), Draft("ADJUST_LEDGER", 102500, ""), false),
        Triple(disc("AMOUNT_MISMATCH", 100000, 100500), Draft("ADJUST_LEDGER", 100000, ""), false),
        Triple(disc("AMOUNT_MISMATCH", 100000, 102500), Draft("REQUEST_REISSUE", null, ""), true),
        Triple(disc("AMOUNT_MISMATCH", 100000, 102500), Draft("RELEASE_ALL", null, ""), false),
        Triple(disc("DUPLICATE_CHARGE", 5000, 10000), Draft("REFUND_REQUEST", 5000, ""), true),
        Triple(disc("DUPLICATE_CHARGE", 5000, 10000), Draft("REFUND_REQUEST", 10000, ""), false),
        Triple(disc("DUPLICATE_CHARGE", 5000, 10000), Draft("ADJUST_LEDGER", 10000, ""), false),
        Triple(disc("MISSING", 5000, null), Draft("RETRY_CALL", null, ""), true),
        Triple(disc("MISSING", 5000, null), Draft("RETRY_CALL", 5000, ""), false),
        Triple(disc("MISSING", 5000, null), Draft("REFUND_REQUEST", 5000, ""), false),
        Triple(disc("UNEXPECTED", null, 1250), Draft("HOLD_PAYOUT", null, ""), true),
        Triple(disc("UNEXPECTED", null, 1250), Draft("ADJUST_LEDGER", 1250, ""), false),
        Triple(disc("CURRENCY_MISMATCH", 5000, 5000), Draft("ESCALATE", null, ""), true),
        Triple(disc("CURRENCY_MISMATCH", 5000, 5000), Draft("ADJUST_LEDGER", 5000, ""), false),
    )
    val fail3 = cases.mapIndexedNotNull { i, (d, p, ok) ->
        if ((validate(d, p).isEmpty()) != ok) "case ${i + 1}: ${d.kind} ${p.action} expected ${if (ok) "accept" else "reject"}" else null
    }
    rows += EvalRow("proposal validator (7 accept, 8 reject)", cases.size, cases.size - fail3.size, fail3)

    val every = reconcile(Ingest().also { it.run() })
    val fail4 = every.mapNotNull { d -> validate(d, offlineDraft(d)).takeIf { it.isNotEmpty() }?.let { "${d.id} offline draft rejected: ${it.first()}" } } +
        every.mapNotNull { d -> if (validate(d, wrongDraft(d)).isEmpty()) "${d.id} wrong draft was accepted" else null }
    rows += EvalRow("offline drafts accepted, scripted wrong drafts rejected", every.size * 2, every.size * 2 - fail4.size, fail4)

    val planner = Planner({ _, _, _, _ -> null }, mapper)
    val plans = listOf(
        Triple("Hire a full-time engineer in Germany starting 2027-02-01 at 6,500 EUR a month", true, "DE"),
        Triple("Onboard a contractor in France from January 20 at 4k EUR monthly", true, "FR"),
        Triple("New employee in Brazil, start 2027-03-01, 15,000 BRL per month", true, "BR"),
        Triple("Hire someone in Tokyo starting 2027-02-01 at 500,000 JPY monthly", false, "JP"),
        Triple("Hire an engineer in Germany at 6,000 EUR a month", false, "DE"),
        Triple("Hire an engineer, start 2027-02-01, 6000 a month", false, ""),
    )
    val fail5 = plans.mapNotNull { (text, ok, c) ->
        val p = planner.plan(text, "eval", false)
        if (p.ok != ok || (c.isNotEmpty() && p.country != c)) "\"${text.take(40)}\": ok=${p.ok} country=${p.country}" else null
    }
    rows += EvalRow("hire request to plan", plans.size, plans.size - fail5.size, fail5)
    return rows
}
