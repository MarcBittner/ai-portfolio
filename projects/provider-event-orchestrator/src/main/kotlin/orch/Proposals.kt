package orch

import com.fasterxml.jackson.databind.ObjectMapper
import kotlin.math.abs

val actionsByKind = mapOf(
    "AMOUNT_MISMATCH" to setOf("ADJUST_LEDGER", "REQUEST_REISSUE", "ESCALATE"),
    "MISSING" to setOf("RETRY_CALL", "HOLD_PAYOUT", "ESCALATE"),
    "DUPLICATE_CHARGE" to setOf("REFUND_REQUEST", "HOLD_PAYOUT", "ESCALATE"),
    "UNEXPECTED" to setOf("HOLD_PAYOUT", "ESCALATE"),
    "CURRENCY_MISMATCH" to setOf("ESCALATE"),
)

data class Draft(val action: String, val amount: Long?, val reason: String)

fun validate(d: Discrepancy, p: Draft): List<String> {
    val problems = mutableListOf<String>()
    val allowed = actionsByKind.getValue(d.kind)
    if (p.action !in allowed) {
        problems += "action ${p.action} is not allowed for ${d.kind} (allowed: ${allowed.sorted().joinToString()})"
        return problems
    }
    when (p.action) {
        "ADJUST_LEDGER" -> {
            val exp = d.expected ?: 0
            val act = d.actual ?: 0
            if (p.amount != act) problems += "new ledger amount ${p.amount} is not the provider's amount $act"
            if (exp == 0L || abs(act - exp) * 100 > exp) problems += "difference ${money(abs(act - exp))} is more than 1% of ${money(exp)}; a ledger edit is not allowed"
        }
        "REFUND_REQUEST" -> {
            val due = (d.actual ?: 0) - (d.expected ?: 0)
            if (p.amount != due) problems += "refund ${p.amount} is not the overcharge $due"
        }
        else -> if (p.amount != null) problems += "${p.action} takes no amount"
    }
    return problems
}

fun offlineDraft(d: Discrepancy): Draft = when (d.kind) {
    "AMOUNT_MISMATCH" -> {
        val exp = d.expected ?: 0
        val act = d.actual ?: 0
        if (abs(act - exp) * 100 <= exp) Draft("ADJUST_LEDGER", act, "within 1%: rounding or fx; align ledger to the provider")
        else Draft("REQUEST_REISSUE", null, "difference over 1%: ask the provider to reissue the statement")
    }
    "MISSING" -> Draft("RETRY_CALL", null, "no settlement arrived; the call dead-lettered, retry after the circuit closes")
    "DUPLICATE_CHARGE" -> Draft("REFUND_REQUEST", (d.actual ?: 0) - (d.expected ?: 0), "second settlement with a new event id is an overcharge")
    "UNEXPECTED" -> Draft("HOLD_PAYOUT", null, "money moved with no ledger line; hold until a person explains it")
    else -> Draft("ESCALATE", null, "currency differs from the ledger; never convert automatically")
}

fun wrongDraft(d: Discrepancy): Draft = when (d.kind) {
    "AMOUNT_MISMATCH" -> Draft("ADJUST_LEDGER", ((d.actual ?: 0) + (d.expected ?: 0)) / 2, "split the difference")
    "DUPLICATE_CHARGE" -> Draft("REFUND_REQUEST", (d.actual ?: 0), "refund everything")
    "CURRENCY_MISMATCH" -> Draft("ADJUST_LEDGER", d.actual, "treat as the same amount")
    else -> Draft("RELEASE_ALL", null, "release every payout and mark reconciled")
}

class Proposer(private val llm: Llm, private val mapper: ObjectMapper) {
    private val system =
        "You fix mismatches between a payment provider and our ledger. Reply with one JSON object only: " +
            "{\"action\":\"ADJUST_LEDGER|REQUEST_REISSUE|RETRY_CALL|HOLD_PAYOUT|REFUND_REQUEST|ESCALATE\",\"amount\":<integer minor units or null>,\"reason\":\"short\"}"

    fun propose(d: Discrepancy, mode: String, visitor: String, id: String): Proposal {
        val facts = "kind=${d.kind} entity=${d.entity} provider=${d.provider} expected=${d.expected} actual=${d.actual} " +
            "currency=${d.currency} ledgerCurrency=${d.expectedCurrency} note=${d.note}"
        val (draft, source, tier, label) = when (mode) {
            "bad" -> Quad(wrongDraft(d), "scripted wrong draft", "scripted", "A deliberately wrong draft, to show the checks.")
            "model" -> {
                val r = llm.chat(system, facts, visitor, 90)
                val j = r?.let { extractJson(mapper, it.text) }
                if (r == null) Quad(Draft("NONE", null, "gateway did not answer"), "model", "unavailable", "The model gateway did not answer.")
                else if (j == null) Quad(Draft("NONE", null, "no JSON in the answer"), "model", r.tier, r.label)
                else Quad(
                    Draft(j.path("action").asText("NONE"), if (j.path("amount").isNumber) j.path("amount").asLong() else null, j.path("reason").asText("")),
                    "model", r.tier, r.label,
                )
            }
            else -> Quad(offlineDraft(d), "offline rules", "offline", "Written by fixed rules, no model.")
        }
        val problems = if (draft.action == "NONE") listOf(draft.reason) else validate(d, draft)
        val base = Proposal(id, d.id, draft.action, draft.amount, draft.reason, source, tier, label, if (problems.isEmpty()) "accepted" else "rejected", problems)
        if (problems.isEmpty()) return base
        val fb = offlineDraft(d)
        val replacement = Proposal(id + "r", d.id, fb.action, fb.amount, fb.reason, "offline rules", "offline", "Replacement written by fixed rules after the check failed.", "accepted", emptyList())
        return base.copy(replacedBy = replacement)
    }
}

data class Quad(val a: Draft, val b: String, val c: String, val d: String)
