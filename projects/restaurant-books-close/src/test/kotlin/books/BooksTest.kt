package books

import io.ktor.client.request.post
import io.ktor.client.request.setBody
import io.ktor.client.statement.bodyAsText
import io.ktor.http.ContentType
import io.ktor.http.HttpStatusCode
import io.ktor.http.contentType
import io.ktor.server.testing.testApplication
import java.io.File
import java.sql.SQLException
import kotlin.concurrent.thread
import kotlin.test.BeforeTest
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith
import kotlin.test.assertFalse
import kotlin.test.assertTrue

private val url = System.getenv("DATABASE_URL") ?: "postgres://postgres:postgres@127.0.0.1:5432/app"
private val db = Db(url)
private val books = Books(db).also { it.migrate() }

@Suppress("UNCHECKED_CAST")
private fun list(key: String) = books.state()[key] as List<Map<String, Any?>>
private fun open() = list("exceptions").filter { it["status"] == "open" }
private fun item(kind: String) = open().single { it["kind"] == kind }
private fun id(kind: String) = item(kind)["id"] as Long
private fun balances() = list("accounts").associate { it["code"] as String to it["balanceCents"] as Long }

private fun settleEverything() {
    books.deliver(listOf(Sample.lateDeposit))
    books.decide(id("duplicate"), "ignore", null)
    books.decide(id("short"), "chargeback", null)
    books.decide(id("category"), "categorize", "repairs")
}

class BooksTest {
    @BeforeTest
    fun fresh() = books.reset()

    @Test
    fun `the month starts with one of each problem and balanced books`() {
        assertEquals(listOf("category", "duplicate", "late", "short"), open().map { it["kind"] as String }.sorted())
        assertEquals(0L, books.state()["trialBalanceCents"])
    }

    @Test
    fun `redelivering every record in another order changes nothing`() {
        val before = balances() to list("exceptions")
        val again = books.deliver(Sample.firstDelivery.shuffled())
        assertEquals(Delivery(Sample.firstDelivery.size, 0, Sample.firstDelivery.size, 0, 0), again)
        assertEquals(before, balances() to list("exceptions"))
    }

    @Test
    fun `books do not depend on arrival order`() {
        val expected = balances()
        books.clear()
        Sample.firstDelivery.reversed().forEach { books.deliver(listOf(it)) }
        assertEquals(expected, balances())
        assertEquals(4, open().size)
    }

    @Test
    fun `concurrent deliveries post each record once`() {
        val before = list("entries").size
        (1..4).map { thread { books.deliver(listOf(Sample.lateDeposit)) } }.forEach { it.join() }
        assertEquals(before + 1, list("entries").size)
    }

    @Test
    fun `a late deposit clears its own exception`() {
        books.deliver(listOf(Sample.lateDeposit))
        assertTrue(open().none { it["kind"] == "late" })
    }

    @Test
    fun `the same id with different figures is flagged and not posted`() {
        val first = Sample.firstDelivery.first { it.source == "pos" }
        val before = balances()
        val result = books.deliver(listOf(first.copy(data = first.data + ("salesCents" to 1))))
        assertEquals(1, result.changed)
        assertEquals(before, balances())
        assertEquals(5, open().size)
    }

    @Test
    fun `the month closes only when nothing is open and then refuses postings`() {
        assertFailsWith<Refused> { books.close() }
        settleEverything()
        assertEquals(0L, balances()["in_transit"])
        assertEquals(0L, balances()["uncategorized"])
        books.close()
        val late = EntryRequest("loyalty", "L-1", "2026-11-30", "late", listOf(Line("sales", 100), Line("bank", -100)))
        assertFailsWith<Refused> { books.post(late) }
    }

    @Test
    fun `a record arriving after close is posted in the next month`() {
        settleEverything()
        books.close()
        books.deliver(listOf(Feed("bank", "BNK-LATE", mapOf("date" to "2026-11-29", "description" to "ACH DEBIT NORTHSIDE PRODUCE", "amountCents" to -500))))
        val posted = list("entries").single { it["ref"] == "BNK-LATE" }
        assertEquals("2026-12-01", posted["date"])
    }

    @Test
    fun `the database itself refuses unbalanced, edited and deleted entries`() {
        assertFailsWith<SQLException> {
            db.tx { c ->
                c.exec("INSERT INTO journal_entry(business_date, source, source_ref, memo, request_hash) VALUES ('2026-11-02','x','y','z','h')")
                c.exec("INSERT INTO journal_line(entry_id, account_code, amount_cents) SELECT max(id), 'bank', 5 FROM journal_entry")
            }
        }
        assertFailsWith<SQLException> { db.tx { it.exec("UPDATE journal_line SET amount_cents = amount_cents + 1") } }
        assertFailsWith<SQLException> { db.tx { it.exec("DELETE FROM journal_entry") } }
    }

    @Test
    fun `another team can post once and cannot reuse a reference`() = testApplication {
        application { api(books, File("web/dist")) }
        suspend fun send(ref: String, debit: Int, credit: Int) = client.post("/api/ledger/entries") {
            contentType(ContentType.Application.Json)
            setBody(
                """{"source":"gift-cards","sourceRef":"$ref","date":"2026-11-20","memo":"m","lines":[{"account":"bank","amountCents":$debit},{"account":"sales","amountCents":$credit}]}""",
            )
        }
        assertEquals(HttpStatusCode.Created, send("G-1", 500, -500).status)
        assertEquals(HttpStatusCode.OK, send("G-1", 500, -500).status)
        assertEquals(HttpStatusCode.Conflict, send("G-1", 900, -900).status)
        val bad = send("G-2", 500, -400)
        assertEquals(HttpStatusCode.UnprocessableEntity, bad.status)
        assertTrue("does not balance" in bad.bodyAsText())
    }

    @Test
    fun `only accounts that pass on unseen lines are posted automatically`() {
        val report = evaluate(Sample.training, Sample.heldOut).associateBy { it.account }
        assertTrue(report.getValue("food").autoPost)
        assertFalse(report.getValue("repairs").autoPost)
        assertTrue(report.values.filter { it.autoPost }.all { it.correct >= it.suggested * PRECISION_BAR })
    }
}
