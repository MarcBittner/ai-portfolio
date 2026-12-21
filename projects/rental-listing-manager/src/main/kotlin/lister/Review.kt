package lister

data class Finding(val rule: String, val line: Int, val message: String)
data class ReviewCase(val id: String, val title: String, val prompt: String, val diff: String)
data class ReviewResult(val caseId: String, val findings: List<Finding>, val verdict: String, val summary: String?, val summaryTier: String)

object Review {
    private val sql = Regex("""(SELECT|UPDATE|INSERT|DELETE)\b""", RegexOption.IGNORE_CASE)

    fun check(diff: String): List<Finding> {
        val lines = diff.lines()
        val out = mutableListOf<Finding>()
        val added = lines.withIndex().filter { it.value.startsWith("+") && !it.value.startsWith("+++") }
        val touchesListing = added.any { sql.containsMatchIn(it.value) && it.value.contains("listing", ignoreCase = true) }
        if (touchesListing && added.none { it.value.contains("partner_id") }) {
            out += Finding("tenant-scope", added.first { sql.containsMatchIn(it.value) }.index + 1, "query on listings never filters by partner_id, so one partner could read or change another's rows")
        }
        added.firstOrNull { it.value.contains("UPDATE listing", ignoreCase = true) && !it.value.contains("version", ignoreCase = true) }?.let { l ->
            val tail = lines.drop(l.index).take(3).joinToString(" ")
            if (!tail.contains("version", ignoreCase = true)) out += Finding("optimistic-lock", l.index + 1, "UPDATE has no version check; two editors silently overwrite each other")
        }
        var loopIndent = -1
        for ((i, raw) in added) {
            val t = raw.drop(1)
            val indent = t.length - t.trimStart().length
            if (loopIndent >= 0 && t.isNotBlank() && indent <= loopIndent) loopIndent = -1
            if (loopIndent >= 0 && (t.contains("SELECT") || t.contains(".get("))) {
                out += Finding("n-plus-one", i + 1, "a database read inside a loop: one query per row instead of one query for all rows"); loopIndent = -1
            }
            if (Regex("""\bfor \(|\.forEach""").containsMatchIn(t)) loopIndent = indent
        }
        added.firstOrNull { sql.containsMatchIn(it.value) && (Regex("""["'][^"']*(SELECT|UPDATE|INSERT|DELETE)[^"']*["']\s*\+""").containsMatchIn(it.value) || it.value.contains("$")) }
            ?.let { out += Finding("sql-concat", it.index + 1, "SQL text is built by string concatenation; use bound parameters") }
        val files = lines.filter { it.startsWith("+++ ") }
        if (files.any { it.contains("src/main") } && files.none { it.contains("src/test") }) {
            out += Finding("missing-test", 0, "production code changed with no test in the same change")
        }
        return out
    }

    fun verdict(f: List<Finding>) = if (f.isEmpty()) "approve" else "changes requested (${f.size})"

    val cases = listOf(
        ReviewCase(
            "bulk-rent-draft", "First AI draft: raise rent on many listings",
            "Add an endpoint that raises the rent of every listing in a property by a percentage.",
            """
            +++ b/src/main/kotlin/lister/Bulk.kt
            +fun raiseRent(propertyId: Long, pct: Int) {
            +    val ids = ids(propertyId)
            +    ids.forEach { id ->
            +        val l = db.get(id)
            +        db.exec("UPDATE listing SET rent_cents = " + (l.rentCents * (100 + pct) / 100) + " WHERE id = " + id)
            +    }
            +}
            """.trimIndent(),
        ),
        ReviewCase(
            "bulk-rent-revised", "Revised draft after the review comments",
            "Same feature, rewritten to answer the findings.",
            """
            +++ b/src/main/kotlin/lister/Bulk.kt
            +++ b/src/test/kotlin/lister/BulkTest.kt
            +fun raiseRent(p: Partner, propertyId: Long, pct: Int) = tx { c ->
            +    c.prepareStatement(RAISE_RENT_SQL).use { it.setInt(1, pct); it.setLong(2, propertyId); it.setLong(3, p.id); it.executeUpdate() }
            +}
            +const val RAISE_RENT_SQL = "UPDATE listing SET rent_cents = rent_cents * (100 + ?) / 100, version = version + 1 WHERE property_id IN (SELECT id FROM property WHERE id = ? AND partner_id = ?) AND status <> 'RENTED'"
            """.trimIndent(),
        ),
    )
}
