package triage

import java.net.URI
import java.net.http.HttpClient
import java.net.http.HttpRequest
import java.net.http.HttpResponse
import kotlin.math.abs
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFalse
import kotlin.test.assertTrue

private val db by lazy { Db(System.getenv("DATABASE_URL") ?: error("set DATABASE_URL to an empty PostgreSQL database")) }

class TriageTest {
    @Test
    fun `every fix draws the same chart as the slow query`() {
        for (case in CASES) {
            val before = runCase(db, case, Version.CURRENT).points
            val after = runCase(db, case, Version.FIXED).points
            assertTrue(before.isNotEmpty(), case.id)
            assertEquals(before.map { it.sensor to it.time }, after.map { it.sensor to it.time }, case.id)
            before.zip(after).forEach { (a, b) ->
                assertTrue(abs(a.avg - b.avg) < 1e-6 && a.low == b.low && a.high == b.high, "${case.id}: $a vs $b")
            }
        }
    }

    @Test
    fun `every fixed query stays within its work budget and every slow one breaks it`() {
        for (case in CASES) {
            val slow = Measured(explain(db, case, Version.CURRENT), runCase(db, case, Version.CURRENT), null)
            val fixed = Measured(explain(db, case, Version.FIXED), runCase(db, case, Version.FIXED), null)
            assertTrue(fixed.within(case.budget), "${case.id}: ${fixed.plan.pages} pages, ${fixed.result.rowsFromDb} rows")
            assertFalse(slow.within(case.budget), "${case.id}: ${slow.plan.pages} pages, ${slow.result.rowsFromDb} rows")
            assertFalse(fixed.plan.fullScan, case.id)
        }
    }

    @Test
    fun `percentiles use the nearest rank`() {
        val samples = (1..100).map { it.toDouble() }
        assertEquals(50.0, percentile(samples, 0.50))
        assertEquals(95.0, percentile(samples, 0.95))
        assertEquals(7.0, percentile(listOf(7.0), 0.99))
        assertFalse(summarize(samples, 1.0, 94).met)
        assertTrue(summarize(samples, 1.0, 95).met)
    }

    @Test
    fun `plan parsing reads the top node's pages only`() {
        val plan = parsePlan(
            listOf(
                "Sort  (actual time=1..2 rows=3 loops=1)",
                "  Buffers: shared hit=40 read=2",
                "  ->  Seq Scan on samples  (actual time=1..2 rows=3 loops=1)",
                "        Rows Removed by Filter: 900",
                "        Buffers: shared hit=40 read=2",
                "Planning:",
                "  Buffers: shared hit=999",
            ),
        )
        assertEquals(42, plan.pages)
        assertEquals(900, plan.rowsRemovedByFilter)
        assertTrue(plan.fullScan)
    }

    @Test
    fun `JSON escapes text`() {
        assertEquals("""{"a":"q\"\\\n\u0001","b":[1,2.5,null,true]}""", Json.write(mapOf("a" to "q\"\\\n\u0001", "b" to listOf(1, 2.5, null, true))))
    }

    @Test
    fun `the HTTP API serves the guided path`() {
        val server = serve(db, 0)
        try {
            val client = HttpClient.newHttpClient()
            fun call(path: String, post: Boolean = false): Pair<Int, String> {
                val request = HttpRequest.newBuilder(URI("http://127.0.0.1:${server.address.port}$path"))
                if (post) request.POST(HttpRequest.BodyPublishers.noBody())
                val r = client.send(request.build(), HttpResponse.BodyHandlers.ofString())
                return r.statusCode() to r.body()
            }
            assertEquals(200, call("/health").first)
            assertTrue("Reactor 2" in call("/api/cases").second)
            assertTrue("\"withinBudget\":false" in call("/api/cases/reactor-trend/run?version=current").second)
            assertTrue("\"withinBudget\":true" in call("/api/cases/reactor-trend/run?version=fixed").second)
            assertTrue("\"p95\"" in call("/api/cases/reactor-trend/load?version=fixed&target=5000", post = true).second)
            assertEquals(422, call("/api/cases/reactor-trend/load?version=fixed&target=abc", post = true).first)
            assertTrue("Database pages read" in call("/api/cases/reactor-trend/note").second)
            assertEquals(404, call("/api/cases/nope/run").first)
        } finally {
            server.stop(0)
        }
    }
}
