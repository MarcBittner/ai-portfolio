package lister

import java.time.LocalDate
import java.util.UUID
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith
import kotlin.test.assertNotEquals
import kotlin.test.assertTrue

class ListerTest {
    private val today = LocalDate.of(2027, 1, 10)

    private fun svc(): ListingService {
        val db = Db("t" + UUID.randomUUID().toString().replace("-", ""))
        db.init(today)
        return ListingService(db) { today }
    }

    private fun harbor(s: ListingService) = s.partnerByKey("demo-key-harbor")
    private fun pine(s: ListingService) = s.partnerByKey("demo-key-pinecrest")

    private fun draft(propertyId: Long, unit: String = "301") = ListingIn(
        propertyId, unit, 1, 1.0, 600, 190000, today.plusDays(10).toString(),
        "Bright one-bedroom with a view", "A bright one-bedroom with new floors, a view of the river and a quiet courtyard.",
    )

    @Test
    fun unknownKeyIsRejected() {
        assertFailsWith<Unauthorized> { svc().partnerByKey("nope") }
    }

    @Test
    fun partnerNeverSeesAnotherPartnersListing() {
        val s = svc()
        val h = harbor(s)
        val theirs = s.list(pine(s).id, null, null, null, 0, 50).items.first()
        assertFailsWith<NotFound> { s.get(h.id, theirs.id) }
        assertFailsWith<NotFound> { s.update(h, theirs.id, draft(theirs.propertyId), theirs.version) }
        assertFailsWith<NotFound> { s.transition(h, theirs.id, "pause", theirs.version) }
        assertEquals(0, s.list(h.id, null, null, theirs.propertyId, 0, 50).total)
    }

    @Test
    fun cannotCreateOnAnotherPartnersProperty() {
        val s = svc()
        val foreign = s.properties(pine(s).id).first().id
        assertFailsWith<NotFound> { s.create(harbor(s), draft(foreign)) }
    }

    @Test
    fun listFiltersAndPages() {
        val s = svc()
        val h = harbor(s).id
        val all = s.list(h, null, null, null, 0, 50)
        assertEquals(6, all.total)
        assertEquals(3, s.list(h, "published", null, null, 0, 50).total)
        assertEquals(1, s.list(h, null, "laundry", null, 0, 50).total)
        val p0 = s.list(h, null, null, null, 0, 4)
        val p1 = s.list(h, null, null, null, 1, 4)
        assertEquals(4, p0.items.size)
        assertEquals(2, p1.items.size)
        assertTrue(p0.items.none { a -> p1.items.any { it.id == a.id } })
    }

    @Test
    fun duplicateUnitIsAConflict() {
        val s = svc()
        val prop = s.properties(harbor(s).id).first().id
        assertFailsWith<Conflict> { s.create(harbor(s), draft(prop, "101")) }
    }

    @Test
    fun staleEditIsRejectedAndFreshEditBumpsVersion() {
        val s = svc()
        val h = harbor(s)
        val l = s.list(h.id, "draft", null, null, 0, 10).items.first()
        val a = s.update(h, l.id, draft(l.propertyId, l.unitNo).copy(headline = "Bright studio near the river"), l.version)
        assertEquals(l.version + 1, a.version)
        val e = assertFailsWith<Stale> { s.update(h, l.id, draft(l.propertyId, l.unitNo), l.version) }
        assertEquals(409, e.status)
    }

    @Test
    fun publishNeedsTheRentersMinimum() {
        val s = svc()
        val h = harbor(s)
        val l = s.list(h.id, "draft", null, null, 0, 10).items.first()
        val e = assertFailsWith<Invalid> { s.transition(h, l.id, "publish", l.version) }
        assertTrue(e.errors.any { it.field == "headline" })
        val fixed = s.update(h, l.id, draft(l.propertyId, l.unitNo), l.version)
        assertEquals("PUBLISHED", s.transition(h, l.id, "publish", fixed.version).status)
    }

    @Test
    fun stateMachineRejectsBadMoves() {
        val s = svc()
        val h = harbor(s)
        val pub = s.list(h.id, "published", null, null, 0, 10).items.first()
        assertFailsWith<Conflict> { s.transition(h, pub.id, "reopen", pub.version) }
        val rented = s.transition(h, pub.id, "rent", pub.version)
        assertFailsWith<Conflict> { s.update(h, pub.id, draft(pub.propertyId, pub.unitNo), rented.version) }
        assertEquals("DRAFT", s.transition(h, pub.id, "reopen", rented.version).status)
        assertFailsWith<Stale> { s.transition(h, pub.id, "pause", pub.version) }
    }

    @Test
    fun everyChangeWritesAnEvent() {
        val s = svc()
        val h = harbor(s)
        val l = s.create(h, draft(s.properties(h.id).first().id))
        s.update(h, l.id, draft(l.propertyId, l.unitNo).copy(rentCents = 200000), l.version)
        val ev = s.events(h.id, l.id).map { it.action }
        assertEquals(listOf("edit", "create"), ev)
        assertTrue(s.events(h.id, l.id).first().detail.contains("rent"))
    }

    private val csv = """
        property_id,unit_no,beds,baths,sqft,rent,available_on,headline
        PID,401,1,1,650,1900,2027-02-01,Fresh one-bedroom
        PID,101,1,1,650,1900,2027-02-01,Duplicate unit number
        PID,402,x,1,650,1900,2027-02-01,Bad number
        PID,403,2,1,800,2100,2027-02-01,Two bedroom
    """.trimIndent()

    @Test
    fun importRejectsBadRowsOnlyAndReplaysByKey() {
        val s = svc()
        val h = harbor(s)
        val pid = s.properties(h.id).first().id
        val body = csv.replace("PID", pid.toString())
        val r1 = s.importCsv(h, "k1", body)
        assertEquals(2, r1.created)
        assertEquals(2, r1.rejected)
        assertEquals(listOf(true, false, false, true), r1.rows.map { it.ok })
        val before = s.list(h.id, null, null, null, 0, 50).total
        val r2 = s.importCsv(h, "k1", body)
        assertTrue(r2.replayed)
        assertEquals(r1.rows.map { it.listingId }, r2.rows.map { it.listingId })
        assertEquals(before, s.list(h.id, null, null, null, 0, 50).total)
        assertNotEquals(true, s.importCsv(h, "k2", body).replayed)
    }

    @Test
    fun importNeedsAKeyAndTheColumns() {
        val s = svc()
        assertFailsWith<Invalid> { s.importCsv(harbor(s), "", csv) }
        assertFailsWith<Invalid> { s.importCsv(harbor(s), "k", "unit_no\n1") }
    }

    @Test
    fun reviewFlagsTheFirstDraftAndPassesTheRevision() {
        val first = Review.check(Review.cases[0].diff).map { it.rule }.toSet()
        assertEquals(setOf("tenant-scope", "optimistic-lock", "n-plus-one", "sql-concat", "missing-test"), first)
        assertEquals(emptyList(), Review.check(Review.cases[1].diff))
    }
}
