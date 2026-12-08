package orch

data class Event(
    val provider: String,
    val eventId: String,
    val entity: String,
    val seq: Int,
    val type: String,
    val amount: Long? = null,
    val currency: String? = null,
    val memo: String? = null,
)

data class Call(val callId: String, val provider: String, val entity: String, val outcomes: List<Int>)

data class LedgerLine(val entity: String, val provider: String, val expected: Long, val currency: String, val what: String)

data class LogLine(val step: Int, val kind: String, val ref: String, val detail: String)

data class Settlement(val eventId: String, val amount: Long, val currency: String)

data class EntityState(
    var applied: Int = 0,
    val settlements: MutableList<Settlement> = mutableListOf(),
    val held: MutableMap<Int, Event> = mutableMapOf(),
)

data class ReplayResult(
    val log: List<LogLine>,
    val counts: Map<String, Int>,
    val breaker: Map<String, String>,
    val deadLetters: List<String>,
)

data class Discrepancy(
    val id: String,
    val kind: String,
    val entity: String,
    val provider: String,
    val expected: Long?,
    val actual: Long?,
    val currency: String,
    val expectedCurrency: String?,
    val note: String,
)

data class Proposal(
    val id: String,
    val discrepancyId: String,
    val action: String,
    val amount: Long?,
    val reason: String,
    val source: String,
    val tier: String,
    val label: String,
    val verdict: String,
    val problems: List<String>,
    val replacedBy: Proposal? = null,
    var status: String = "pending",
)

data class Plan(
    val request: String,
    val ok: Boolean,
    val abstained: String?,
    val country: String?,
    val workerType: String?,
    val startDate: String?,
    val monthly: Long?,
    val currency: String?,
    val steps: List<PlanStep>,
    val source: String,
    val tier: String,
    val label: String,
    val problems: List<String>,
)

data class PlanStep(val order: Int, val provider: String, val action: String, val gate: String?)

data class AuditEntry(val n: Int, val what: String, val prev: String, val hash: String)
