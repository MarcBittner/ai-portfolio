package books

import java.security.MessageDigest
import java.sql.Connection
import java.time.LocalDate

data class Line(val account: String, val amountCents: Long)

data class EntryRequest(val source: String, val sourceRef: String, val date: String, val memo: String, val lines: List<Line>)

data class Posted(val entryId: Long, val replay: Boolean)

class Refused(message: String, val status: Int = 422) : RuntimeException(message)

fun sha256(text: String): String =
    MessageDigest.getInstance("SHA-256").digest(text.toByteArray()).joinToString("") { "%02x".format(it) }

/** The only way money reaches the ledger. Positive amounts are debits, negative amounts are credits. */
object Ledger {
    fun post(c: Connection, e: EntryRequest): Posted {
        if (e.source.isBlank() || e.sourceRef.isBlank()) throw Refused("A source and a reference are required.")
        val date = runCatching { LocalDate.parse(e.date) }.getOrElse { throw Refused("The date must look like 2026-11-30.") }
        val hash = sha256("${e.date}|${e.memo}|" + e.lines.joinToString(";") { "${it.account}=${it.amountCents}" })
        lock(c)
        c.query("SELECT id, request_hash FROM journal_entry WHERE source = ? AND source_ref = ?", e.source, e.sourceRef) {
            it.getLong(1) to it.getString(2)
        }.firstOrNull()?.let { (id, seen) ->
            if (seen != hash) throw Refused("Reference ${e.sourceRef} was already used for a different entry. Nothing was posted.", 409)
            return Posted(id, true)
        }
        if (e.lines.size < 2 || e.lines.sumOf { it.amountCents } != 0L) {
            throw Refused("The entry does not balance: debits and credits must add up to zero.")
        }
        if (e.lines.any { it.amountCents == 0L }) throw Refused("A line cannot be zero.")
        val known = c.query("SELECT code FROM account") { it.getString(1) }.toSet()
        e.lines.firstOrNull { it.account !in known }?.let { throw Refused("There is no account ${it.account}.") }
        if (isClosed(c, e.date.take(7))) throw Refused("${monthName(e.date.take(7))} is closed. Date the entry in an open month.", 409)

        val id = c.query(
            "INSERT INTO journal_entry(business_date, source, source_ref, memo, request_hash) VALUES (?,?,?,?,?) RETURNING id",
            date, e.source, e.sourceRef, e.memo, hash,
        ) { it.getLong(1) }.single()
        e.lines.forEach { c.exec("INSERT INTO journal_line(entry_id, account_code, amount_cents) VALUES (?,?,?)", id, it.account, it.amountCents) }
        return Posted(id, false)
    }

    /** Serialises writers, so two deliveries of one record cannot both pass the "not seen yet" check. */
    fun lock(c: Connection) {
        c.query("SELECT pg_advisory_xact_lock(1)") { }
    }

    fun isClosed(c: Connection, month: String) =
        c.query("SELECT 1 FROM closed_month WHERE month = ?", month) { true }.isNotEmpty()

    fun balance(c: Connection, account: String): Long =
        c.query("SELECT coalesce(sum(amount_cents),0) FROM journal_line WHERE account_code = ?", account) { it.getLong(1) }.single()
}

fun monthName(month: String): String =
    LocalDate.parse("$month-01").month.name.lowercase().replaceFirstChar { it.uppercase() } + " " + month.take(4)
