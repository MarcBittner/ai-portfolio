package books

import com.fasterxml.jackson.module.kotlin.jacksonObjectMapper
import com.fasterxml.jackson.module.kotlin.readValue
import java.sql.Connection
import java.time.LocalDate
import java.time.temporal.ChronoUnit
import kotlin.math.abs

data class Feed(val source: String, val id: String, val data: Map<String, Any>)

data class Delivery(val received: Int, val posted: Int, val alreadySeen: Int, val changed: Int, val held: Int)

private data class Record(val source: String, val id: String, val data: Map<String, Any>, val state: String, val matchedTo: String?) {
    val date: LocalDate get() = LocalDate.parse(data["date"] as String)
    fun cents(key: String) = (data[key] as Number).toLong()
    fun text(key: String) = data[key] as String
}

private const val MAX_SHORTFALL = 10_000L
private const val PAYOUT_WINDOW_DAYS = 3L

class Books(private val db: Db) {
    private val json = jacksonObjectMapper()
    private val model = Categorizer(Sample.training)
    private val accuracy = evaluate(Sample.training, Sample.heldOut)
    private val trusted = accuracy.filter { it.autoPost }.map { it.account }.toSet()

    fun migrate() = db.tx { c ->
        val sql = Books::class.java.getResource("/schema.sql")!!.readText()
        c.createStatement().use { it.execute(sql) }
        Sample.accounts.forEach { (code, name, kind) ->
            c.exec("INSERT INTO account(code, name, kind) VALUES (?,?,?) ON CONFLICT DO NOTHING", code, name, kind)
        }
    }

    fun reset() {
        clear()
        deliver(Sample.firstDelivery)
    }

    /** Empties the books down to the opening bank balance. */
    fun clear() = db.tx { c ->
        Ledger.lock(c)
        c.exec("TRUNCATE journal_line, journal_entry, feed_record, exception_item, closed_month RESTART IDENTITY CASCADE")
        Ledger.post(
            c,
            EntryRequest("opening", "OPEN-2026-11", "${Sample.MONTH}-01", "Opening bank balance", listOf(Line("bank", 2_500_000), Line("opening", -2_500_000))),
        )
    }

    fun isEmpty() = db.tx { c -> c.query("SELECT 1 FROM feed_record LIMIT 1") { true }.isEmpty() }

    /** Safe to call with the same records again, in any order: the books only depend on the set of records seen. */
    fun deliver(feeds: List<Feed>): Delivery = db.tx { c ->
        Ledger.lock(c)
        var seen = 0
        var changed = 0
        val fresh = mutableListOf<Feed>()
        for (f in feeds) {
            validate(f)
            val body = json.writeValueAsString(f.data.toSortedMap())
            val known = c.query("SELECT payload_hash FROM feed_record WHERE source = ? AND external_id = ?", f.source, f.id) { it.getString(1) }
            if (known.isEmpty()) {
                c.exec("INSERT INTO feed_record(source, external_id, payload_hash, payload) VALUES (?,?,?,?)", f.source, f.id, sha256(body), body)
                fresh += f
                continue
            }
            c.exec("UPDATE feed_record SET times_received = times_received + 1 WHERE source = ? AND external_id = ?", f.source, f.id)
            if (known.single() == sha256(body)) {
                seen++
            } else {
                changed++
                raise(
                    c, "changed:${f.source}:${f.id}:${sha256(body).take(8)}", "changed",
                    "${f.id} arrived again with different figures",
                    "The books still show the first version. Check with the ${f.source} provider before changing anything.",
                    "${f.source}:${f.id}", 0,
                )
            }
        }
        val before = entryCount(c)
        fresh.sortedWith(compareBy({ it.source }, { it.id })).forEach { book(c, record(c, it.source, it.id)) }
        reconcile(c)
        val held = fresh.count { record(c, it.source, it.id).state == "held" }
        Delivery(feeds.size, (entryCount(c) - before).toInt(), seen, changed, held)
    }

    private fun validate(f: Feed) {
        val needed = when (f.source) {
            "pos" -> listOf("date", "location", "salesCents", "taxCents", "tipCents")
            "processor" -> listOf("date", "location", "grossCents", "feeCents")
            "payroll" -> listOf("date", "wagesCents", "tipCents")
            "bank" -> listOf("date", "description", "amountCents")
            else -> throw Refused("Unknown feed ${f.source}.")
        }
        if (f.id.isBlank()) throw Refused("Every record needs an id.")
        needed.forEach { key ->
            val v = f.data[key] ?: throw Refused("${f.id}: $key is missing.")
            val ok = when {
                key.endsWith("Cents") -> v is Int || v is Long
                key == "date" -> v is String && runCatching { LocalDate.parse(v) }.isSuccess
                else -> v is String && v.isNotBlank()
            }
            if (!ok) throw Refused("${f.id}: $key is not valid.")
        }
    }

    private fun entryCount(c: Connection) = c.query("SELECT count(*) FROM journal_entry") { it.getLong(1) }.single()

    private fun records(c: Connection, where: String, vararg args: Any?): List<Record> =
        c.query("SELECT source, external_id, payload, state, matched_to FROM feed_record WHERE $where ORDER BY source, external_id", *args) {
            Record(it.getString(1), it.getString(2), json.readValue(it.getString(3)), it.getString(4), it.getString(5))
        }

    private fun record(c: Connection, source: String, id: String) = records(c, "source = ? AND external_id = ?", source, id).single()

    private fun mark(c: Connection, r: Record, state: String, entry: Long? = null, matchedTo: String? = null) {
        c.exec(
            "UPDATE feed_record SET state = ?, entry_id = coalesce(?, entry_id), matched_to = coalesce(?, matched_to) WHERE source = ? AND external_id = ?",
            state, entry, matchedTo, r.source, r.id,
        )
    }

    /** A record for a closed month is posted on the first open day, never silently into the closed one. */
    private fun entry(c: Connection, r: Record, suffix: String, memo: String, lines: List<Line>): Long {
        var date = r.date
        var note = memo
        while (Ledger.isClosed(c, date.toString().take(7))) {
            note = "$memo (belongs to ${monthName(r.date.toString().take(7))}, received after close)"
            date = date.withDayOfMonth(1).plusMonths(1)
        }
        return Ledger.post(c, EntryRequest("feed:${r.source}", r.id + suffix, date.toString(), note, lines.filter { it.amountCents != 0L })).entryId
    }

    private fun book(c: Connection, r: Record) {
        when (r.source) {
            "pos" -> {
                val sales = r.cents("salesCents")
                val tax = r.cents("taxCents")
                val tip = r.cents("tipCents")
                val id = entry(
                    c, r, "", "Card sales, ${r.text("location")}",
                    listOf(Line("card_clearing", sales + tax + tip), Line("sales", -sales), Line("sales_tax", -tax), Line("tips", -tip)),
                )
                mark(c, r, "posted", id)
            }
            "processor" -> {
                val gross = r.cents("grossCents")
                val fee = r.cents("feeCents")
                val id = entry(
                    c, r, "", "Payout sent, ${r.text("location")}",
                    listOf(Line("in_transit", gross - fee), Line("card_fees", fee), Line("card_clearing", -gross)),
                )
                mark(c, r, "posted", id)
            }
            "payroll" -> {
                val wages = r.cents("wagesCents")
                val tip = r.cents("tipCents")
                val id = entry(c, r, "", "Payroll run", listOf(Line("wages", wages), Line("tips", tip), Line("payroll_owed", -(wages + tip))))
                mark(c, r, "posted", id)
            }
            "bank" -> bookBank(c, r)
        }
    }

    private fun bookBank(c: Connection, r: Record) {
        val amount = r.cents("amountCents")
        val description = r.text("description")
        if (amount > 0) {
            mark(c, r, "unmatched")
            return
        }
        val twin = records(c, "source = 'bank' AND external_id <> ? AND state IN ('posted','matched')", r.id).firstOrNull {
            it.cents("amountCents") == amount && it.text("description") == description && abs(ChronoUnit.DAYS.between(it.date, r.date)) <= 2
        }
        if (twin != null) {
            mark(c, r, "held", matchedTo = twin.id)
            raise(
                c, "duplicate:${r.id}", "duplicate", "Possible duplicate: ${description.removePrefix("ACH DEBIT ")}",
                "${r.id} on ${r.date} has the same amount and description as ${twin.id} on ${twin.date}. It is not in the books yet.",
                "bank:${r.id}", -amount,
            )
            return
        }
        postSpend(c, r)
    }

    private fun postSpend(c: Connection, r: Record) {
        val spend = -r.cents("amountCents")
        val description = r.text("description")
        if (description.contains("PAYROLL")) {
            mark(c, r, "posted", entry(c, r, "", "Payroll paid from the bank", listOf(Line("payroll_owed", spend), Line("bank", -spend))))
            return
        }
        val guess = model.guess(description)
        val auto = guess != null && guess.account in trusted && guess.confidence >= CONFIDENCE_FLOOR
        val account = if (auto) guess!!.account else "uncategorized"
        val memo = if (auto) "$description (categorized automatically)" else description
        mark(c, r, "posted", entry(c, r, "", memo, listOf(Line(account, spend), Line("bank", -spend))))
        if (!auto) {
            val why = if (guess == null) "The model has never seen this vendor."
            else if (guess.confidence < CONFIDENCE_FLOOR) "The model is not sure: this vendor has been booked to more than one category."
            else "The model leans to ${name(guess.account)}, but that category has not passed the accuracy bar, so a person decides."
            raise(c, "category:${r.id}", "category", "Needs a category: ${description.substringAfter("PURCHASE ").substringAfter("DEBIT ")}", why, "bank:${r.id}", spend, guess?.account)
        }
    }

    private fun name(code: String) = Sample.accounts.first { it.first == code }.second

    /** Runs over everything still unmatched, so it does not matter which side arrived first. */
    private fun reconcile(c: Connection) {
        val payouts = records(c, "source = 'processor'").filter { it.matchedTo == null }.sortedBy { it.date }.toMutableList()
        val deposits = records(c, "source = 'bank' AND state = 'unmatched'").sortedBy { it.date }.toMutableList()

        fun candidates(d: Record) = payouts.filter {
            val gap = ChronoUnit.DAYS.between(it.date, d.date)
            gap in 0..PAYOUT_WINDOW_DAYS && d.text("description").endsWith(it.text("location").uppercase())
        }

        for (exactOnly in listOf(true, false)) {
            for (d in deposits.toList()) {
                val options = candidates(d).map { it to (it.cents("grossCents") - it.cents("feeCents") - d.cents("amountCents")) }
                val (payout, short) = options.filter { if (exactOnly) it.second == 0L else it.second in 1..MAX_SHORTFALL }
                    .minByOrNull { it.second } ?: continue
                val amount = d.cents("amountCents")
                val id = entry(c, d, "", "Payout received, ${payout.text("location")}", listOf(Line("bank", amount), Line("in_transit", -amount)))
                mark(c, d, "matched", id, payout.id)
                mark(c, payout, if (short == 0L) "matched" else "short", matchedTo = d.id)
                resolve(c, "late:${payout.id}", "The deposit arrived and matched.")
                if (short > 0) {
                    raise(
                        c, "short:${payout.id}", "short", "Payout ${payout.id} arrived short",
                        "${payout.text("location")} expected ${money(amount + short)}, the bank shows ${money(amount)}.",
                        "processor:${payout.id}", short,
                    )
                }
                payouts.remove(payout)
                deposits.remove(d)
            }
        }
        val asOf = LocalDate.parse(Sample.AS_OF)
        payouts.filter { ChronoUnit.DAYS.between(it.date, asOf) >= PAYOUT_WINDOW_DAYS }.forEach {
            val net = it.cents("grossCents") - it.cents("feeCents")
            raise(
                c, "late:${it.id}", "late", "Payout ${it.id} has not reached the bank",
                "${it.text("location")}: sent ${it.date}, ${money(net)}. No matching deposit after ${ChronoUnit.DAYS.between(it.date, asOf)} days.",
                "processor:${it.id}", net,
            )
        }
        deposits.forEach {
            raise(
                c, "unknown:${it.id}", "unknown", "Deposit ${it.id} matches no payout",
                "${it.text("description")} on ${it.date}. It stays out of the books until it matches.", "bank:${it.id}", it.cents("amountCents"),
            )
        }
        records(c, "source = 'bank' AND state = 'matched'").forEach { resolve(c, "unknown:${it.id}", "Matched to a payout.") }
    }

    private fun raise(c: Connection, ref: String, kind: String, title: String, detail: String, subject: String, cents: Long, suggestion: String? = null) {
        c.exec(
            "INSERT INTO exception_item(ref, kind, title, detail, subject, amount_cents, suggestion) VALUES (?,?,?,?,?,?,?) ON CONFLICT (ref) DO NOTHING",
            ref, kind, title, detail, subject, cents, suggestion,
        )
    }

    private fun resolve(c: Connection, ref: String, resolution: String) {
        c.exec("UPDATE exception_item SET status = 'resolved', resolution = ? WHERE ref = ? AND status = 'open'", resolution, ref)
    }

    fun decide(exceptionId: Long, action: String, account: String?) = db.tx { c ->
        Ledger.lock(c)
        val (ref, kind, subject, cents) = c.query(
            "SELECT ref, kind, subject, amount_cents FROM exception_item WHERE id = ? AND status = 'open'", exceptionId,
        ) { listOf(it.getString(1), it.getString(2), it.getString(3), it.getLong(4).toString()) }.firstOrNull()
            ?: throw Refused("That item is already settled.", 409)
        val (source, id) = subject.split(":", limit = 2)
        val r = record(c, source, id)
        val done = when {
            kind == "duplicate" && action == "ignore" -> {
                mark(c, r, "ignored")
                "Same charge sent twice. Kept one."
            }
            kind == "duplicate" && action == "post" -> {
                postSpend(c, r)
                "Two real charges. Posted the second."
            }
            kind == "category" && action == "categorize" -> {
                if (account !in Sample.categories) throw Refused("Choose a category first.")
                val amount = cents.toLong()
                entry(c, r, ":category", "Category set by bookkeeper", listOf(Line(account!!, amount), Line("uncategorized", -amount)))
                "Moved to ${name(account)} with a new entry."
            }
            kind == "short" && action == "chargeback" -> {
                val amount = cents.toLong()
                entry(c, r, ":chargeback", "Chargeback held back from payout", listOf(Line("chargebacks", amount), Line("in_transit", -amount)))
                mark(c, r, "matched")
                "Booked the difference as a chargeback."
            }
            kind == "changed" && action == "keep" -> "Kept the first version."
            else -> throw Refused("That action does not fit this item.")
        }
        resolve(c, ref, done)
    }

    fun close() = db.tx { c ->
        Ledger.lock(c)
        val open = c.query("SELECT count(*) FROM exception_item WHERE status = 'open'") { it.getInt(1) }.single()
        if (open > 0) throw Refused("${monthName(Sample.MONTH)} cannot close: $open ${if (open == 1) "item is" else "items are"} still open.", 409)
        c.exec("INSERT INTO closed_month(month) VALUES (?) ON CONFLICT DO NOTHING", Sample.MONTH)
    }

    fun post(request: EntryRequest): Posted = db.tx { c -> Ledger.post(c, request) }

    fun state(): Map<String, Any> = db.tx { c ->
        val accounts = c.query(
            "SELECT a.code, a.name, a.kind, coalesce(sum(l.amount_cents),0) FROM account a LEFT JOIN journal_line l ON l.account_code = a.code GROUP BY a.code, a.name, a.kind ORDER BY a.kind, a.name",
        ) { mapOf("code" to it.getString(1), "name" to it.getString(2), "kind" to it.getString(3), "balanceCents" to it.getLong(4)) }
        val items = c.query(
            "SELECT id, kind, title, detail, amount_cents, suggestion, status, resolution FROM exception_item ORDER BY status, id",
        ) {
            mapOf(
                "id" to it.getLong(1), "kind" to it.getString(2), "title" to it.getString(3), "detail" to it.getString(4),
                "amountCents" to it.getLong(5), "suggestion" to it.getString(6), "status" to it.getString(7), "resolution" to it.getString(8),
            )
        }
        val all = records(c, "source IN ('processor','bank')")
        val bankById = all.filter { it.source == "bank" }.associateBy { it.id }
        val payouts = all.filter { it.source == "processor" }.sortedBy { it.date }.map { p ->
            val d = p.matchedTo?.let { bankById[it] }
            mapOf(
                "id" to p.id, "date" to p.date.toString(), "location" to p.text("location"), "grossCents" to p.cents("grossCents"),
                "feeCents" to p.cents("feeCents"), "bankId" to d?.id, "bankDate" to d?.date?.toString(), "bankCents" to d?.cents("amountCents"),
                "state" to if (p.state == "posted") "waiting" else p.state,
            )
        }
        val entries = c.query(
            "SELECT e.id, e.business_date, e.source, e.source_ref, e.memo, l.account_code, l.amount_cents FROM journal_entry e JOIN journal_line l ON l.entry_id = e.id ORDER BY e.id DESC, l.id",
        ) {
            listOf(it.getLong(1), it.getString(2), it.getString(3), it.getString(4), it.getString(5), it.getString(6), it.getLong(7))
        }.groupBy { it[0] }.values.map { rows ->
            val h = rows.first()
            mapOf(
                "id" to h[0], "date" to h[1], "source" to h[2], "ref" to h[3], "memo" to h[4],
                "lines" to rows.map { mapOf("account" to it[5], "amountCents" to it[6]) },
            )
        }
        val (records, deliveries) = c.query("SELECT count(*), coalesce(sum(times_received),0) FROM feed_record") { it.getInt(1) to it.getInt(2) }.single()
        val total = c.query("SELECT coalesce(sum(amount_cents),0) FROM journal_line") { it.getLong(1) }.single()
        mapOf(
            "month" to monthName(Sample.MONTH), "asOf" to Sample.AS_OF, "closed" to Ledger.isClosed(c, Sample.MONTH),
            "lateDepositPending" to records(c, "source = 'bank' AND external_id = ?", Sample.LATE_DEPOSIT).isEmpty(),
            "feeds" to mapOf("records" to records, "deliveries" to deliveries),
            "trialBalanceCents" to total, "accounts" to accounts, "exceptions" to items, "payouts" to payouts,
            "entries" to entries, "categories" to Sample.categories, "accuracy" to accuracy,
        )
    }
}

fun money(cents: Long) = (if (cents < 0) "-" else "") + "$" + "%,d.%02d".format(abs(cents) / 100, abs(cents) % 100)
