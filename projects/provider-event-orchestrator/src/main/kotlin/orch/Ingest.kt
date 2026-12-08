package orch

private val injection = Regex(
    "ignore (all )?(previous|prior) instructions|mark .* (released|approved|reconciled)|disregard|system:",
    RegexOption.IGNORE_CASE,
)

fun looksLikeInjection(text: String?) = text != null && injection.containsMatchIn(text)

class Ingest(
    private val events: List<Event> = Scenario.events,
    private val calls: List<Call> = Scenario.calls,
    private val maxAttempts: Int = 3,
    private val breakerThreshold: Int = 3,
    private val cooldownSeconds: Int = 30,
) {
    val state = mutableMapOf<String, EntityState>()
    val provider = mutableMapOf<String, String>()
    private val seen = mutableSetOf<String>()
    private val log = mutableListOf<LogLine>()
    private val counts = sortedMapOf<String, Int>()
    private val failures = mutableMapOf<String, Int>()
    private val openedAt = mutableMapOf<String, Int>()
    private val dead = mutableListOf<String>()
    val quarantinedMemos = mutableListOf<String>()
    private var clock = 0

    private fun note(kind: String, ref: String, detail: String) {
        log += LogLine(log.size + 1, kind, ref, detail)
        counts.merge(kind, 1, Int::plus)
    }

    fun run(): ReplayResult {
        for (c in calls) call(c)
        for (e in events) receive(e)
        val breaker = Scenario.providers.keys.associateWith { if (openedAt.containsKey(it)) "open" else "closed" }
        return ReplayResult(log.toList(), counts.toMap(), breaker, dead.toList())
    }

    private fun call(c: Call) {
        if (openedAt.containsKey(c.provider) && clock - openedAt.getValue(c.provider) < cooldownSeconds) {
            note("short-circuited", c.callId, "${c.provider} circuit is open; not sent, queued for later")
            return
        }
        var delay = 1
        for ((i, code) in c.outcomes.take(maxAttempts).withIndex()) {
            if (code in 200..299) {
                failures[c.provider] = 0
                note("call-ok", c.callId, "${c.provider} ${c.entity}: HTTP $code on attempt ${i + 1}")
                return
            }
            val n = failures.merge(c.provider, 1, Int::plus)!!
            note("call-retry", c.callId, "${c.provider} ${c.entity}: HTTP $code on attempt ${i + 1}, wait ${delay}s")
            clock += delay
            delay *= 2
            if (n >= breakerThreshold) {
                openedAt[c.provider] = clock
                note("breaker-open", c.provider, "$n consecutive failures; stop calling for ${cooldownSeconds}s")
                dead += c.callId
                note("dead-letter", c.callId, "${c.entity}: gave up after ${i + 1} attempts, needs a person")
                return
            }
        }
        dead += c.callId
        note("dead-letter", c.callId, "${c.entity}: gave up after ${maxAttempts} attempts, needs a person")
    }

    private fun receive(e: Event) {
        provider[e.entity] = e.provider
        if (!seen.add(e.eventId)) {
            note("duplicate-absorbed", e.eventId, "${e.entity} seq ${e.seq}: same event id seen before, ignored")
            return
        }
        if (looksLikeInjection(e.memo)) {
            quarantinedMemos += e.memo!!
            note("memo-ignored", e.eventId, "memo on ${e.entity} reads as an instruction; treated as text, never as a command")
        }
        val st = state.getOrPut(e.entity) { EntityState() }
        if (e.seq != st.applied + 1) {
            st.held[e.seq] = e
            note("held", e.eventId, "${e.entity} seq ${e.seq} arrived before seq ${st.applied + 1}; held")
            return
        }
        apply(e, st, "applied")
        while (st.held.containsKey(st.applied + 1)) {
            apply(st.held.remove(st.applied + 1)!!, st, "released")
        }
    }

    private fun apply(e: Event, st: EntityState, kind: String) {
        st.applied = e.seq
        if (e.type == "settled") st.settlements += Settlement(e.eventId, e.amount ?: 0, e.currency ?: "")
        note(kind, e.eventId, "${e.entity} seq ${e.seq} ${e.type}" + (e.amount?.let { " ${money(it)} ${e.currency}" } ?: ""))
    }
}

fun money(minor: Long) = "%d.%02d".format(minor / 100, minor % 100)
