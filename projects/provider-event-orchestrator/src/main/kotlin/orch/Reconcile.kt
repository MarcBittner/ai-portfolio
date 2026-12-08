package orch

fun reconcile(ingest: Ingest, ledger: List<LedgerLine> = Scenario.ledger): List<Discrepancy> {
    val out = mutableListOf<Discrepancy>()
    fun add(kind: String, entity: String, provider: String, exp: Long?, act: Long?, cur: String, expCur: String?, note: String) {
        out += Discrepancy("D${out.size + 1}", kind, entity, provider, exp, act, cur, expCur, note)
    }
    val byEntity = ledger.associateBy { it.entity }
    for (l in ledger) {
        val settled = ingest.state[l.entity]?.settlements.orEmpty()
        when {
            settled.isEmpty() -> add("MISSING", l.entity, l.provider, l.expected, null, l.currency, l.currency, "no settlement from ${l.provider}")
            settled.size > 1 -> add(
                "DUPLICATE_CHARGE", l.entity, l.provider, l.expected, settled.sumOf { it.amount }, settled.first().currency, l.currency,
                "${settled.size} settlements with different event ids: ${settled.joinToString { it.eventId }}",
            )
            settled[0].currency != l.currency -> add(
                "CURRENCY_MISMATCH", l.entity, l.provider, l.expected, settled[0].amount, settled[0].currency, l.currency,
                "ledger expects ${l.currency}, provider settled in ${settled[0].currency}",
            )
            settled[0].amount != l.expected -> add(
                "AMOUNT_MISMATCH", l.entity, l.provider, l.expected, settled[0].amount, l.currency, l.currency,
                "provider settled ${money(settled[0].amount)} against ${money(l.expected)} expected",
            )
        }
    }
    for ((entity, st) in ingest.state) {
        if (entity !in byEntity && st.settlements.isNotEmpty()) {
            add("UNEXPECTED", entity, ingest.provider.getValue(entity), null, st.settlements.sumOf { it.amount }, st.settlements[0].currency, null, "settlement with no ledger line")
        }
    }
    return out
}
