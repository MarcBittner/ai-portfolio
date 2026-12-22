package booking

import org.junit.jupiter.api.BeforeEach
import org.springframework.beans.factory.annotation.Autowired
import org.springframework.boot.test.context.SpringBootTest
import org.springframework.boot.test.web.client.TestRestTemplate
import org.springframework.http.HttpEntity
import org.springframework.http.HttpHeaders
import org.springframework.http.HttpMethod
import org.springframework.http.HttpStatus
import org.springframework.jdbc.core.JdbcTemplate
import java.time.OffsetDateTime
import java.util.concurrent.CountDownLatch
import java.util.concurrent.Executors
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith
import kotlin.test.assertNull
import kotlin.test.assertTrue

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class BookingApiTest(
    @Autowired val http: TestRestTemplate,
    @Autowired val db: JdbcTemplate,
    @Autowired val bookings: BookingService,
    @Autowired val outbox: Outbox,
    @Autowired val partner: PartnerStudio,
    @Autowired val seed: Seed,
) {
    @BeforeEach
    fun freshData() = seed.reset()

    private fun credits(member: Int) = db.queryForObject("SELECT credits FROM member WHERE id = ?", Int::class.java, member)!!
    private fun booked(classId: Int) = db.queryForObject("SELECT booked FROM class_session WHERE id = ?", Int::class.java, classId)!!
    private fun bookingOf(member: Int, classId: Int) = db.queryForObject(
        "SELECT id FROM booking WHERE member_id = ? AND class_id = ? AND status <> 'CANCELLED'", Int::class.java, member, classId,
    )!!

    private fun post(member: Int, classId: Int, key: String? = null) = http.exchange(
        "/api/bookings", HttpMethod.POST,
        HttpEntity(BookRequest(member, classId), HttpHeaders().apply { key?.let { set("Idempotency-Key", it) } }),
        Map::class.java,
    )

    @Test
    fun `a class is never oversold when requests arrive together`() {
        val pool = Executors.newFixedThreadPool(7)
        val start = CountDownLatch(1)
        val calls = (1..7).map { member -> pool.submit<String> { start.await(); bookings.book(member, 3, null).status } }
        start.countDown()
        val statuses = calls.map { it.get() }
        pool.shutdown()
        assertEquals(1, statuses.count { it == "BOOKED" })
        assertEquals(6, statuses.count { it == "WAITLISTED" })
        assertEquals(1, booked(3))
    }

    @Test
    fun `the same key sent together books and charges once`() {
        val before = credits(5)
        val pool = Executors.newFixedThreadPool(5)
        val calls = (1..5).map { pool.submit<Int> { bookings.book(5, 4, "same-key").bookingId } }
        assertEquals(1, calls.map { it.get() }.distinct().size)
        pool.shutdown()
        assertEquals(before - 7, credits(5))
        assertEquals(1, booked(4))
    }

    @Test
    fun `a replayed request answers 200 and a reused key is refused`() {
        assertEquals(HttpStatus.CREATED, post(5, 4, "k1").statusCode)
        assertEquals(HttpStatus.OK, post(5, 4, "k1").statusCode)
        val reused = post(6, 4, "k1")
        assertEquals(HttpStatus.UNPROCESSABLE_ENTITY, reused.statusCode)
        assertEquals("KEY_REUSED", reused.body!!["code"])
    }

    @Test
    fun `errors carry a stable code`() {
        assertEquals("ALREADY_BOOKED", post(1, 1).body!!["code"])
        assertEquals("NOT_ENOUGH_CREDITS", post(8, 4).body!!["code"])
        assertEquals(HttpStatus.NOT_FOUND, post(1, 99).statusCode)
    }

    @Test
    fun `an early cancel refunds and books the next person on the waitlist`() {
        val ava = credits(1)
        val cho = credits(3)
        val result = bookings.cancel(bookingOf(1, 1))
        assertEquals("Cho", result.promoted)
        assertEquals(ava + 8, credits(1))
        assertEquals(cho - 8, credits(3))
        assertEquals(2, booked(1))
    }

    @Test
    fun `the waitlist skips a member who cannot pay`() {
        bookings.cancel(bookingOf(3, 1))
        bookings.book(8, 1, null)
        bookings.book(5, 1, null)
        assertEquals("Eli", bookings.cancel(bookingOf(1, 1)).promoted)
    }

    @Test
    fun `with auto booking off the spot stays open`() {
        bookings.autoBook = false
        assertNull(bookings.cancel(bookingOf(1, 1)).promoted)
        assertEquals(1, booked(1))
    }

    @Test
    fun `a late cancel keeps the credits and a second cancel is refused`() {
        val dev = credits(4)
        val id = bookingOf(4, 2)
        assertEquals(0, bookings.cancel(id, OffsetDateTime.now()).refunded)
        assertEquals(dev, credits(4))
        assertEquals("ALREADY_CANCELLED", assertFailsWith<BookingError> { bookings.cancel(id) }.code)
    }

    @Test
    fun `updates wait while the partner is down and arrive when it is back`() {
        partner.up = false
        bookings.book(5, 4, null)
        outbox.deliver()
        assertTrue(partner.recent().isEmpty())
        partner.up = true
        db.update("UPDATE outbox SET next_attempt_at = ?", OffsetDateTime.now())
        outbox.deliver()
        assertEquals(listOf("Eli booked Boxing Basics"), partner.recent())
    }

    @Test
    fun `health and state answer`() {
        assertEquals(HttpStatus.OK, http.getForEntity("/health", String::class.java).statusCode)
        post(1, 1)
        val traffic = http.getForObject("/api/state", Map::class.java)["traffic"] as Map<*, *>
        assertEquals(1, traffic["rejected"])
    }
}
