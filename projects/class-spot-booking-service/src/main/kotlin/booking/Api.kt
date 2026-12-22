package booking

import org.springframework.http.HttpStatus
import org.springframework.http.ResponseEntity
import org.springframework.jdbc.core.JdbcTemplate
import org.springframework.web.bind.annotation.DeleteMapping
import org.springframework.web.bind.annotation.ExceptionHandler
import org.springframework.web.bind.annotation.GetMapping
import org.springframework.web.bind.annotation.PathVariable
import org.springframework.web.bind.annotation.PostMapping
import org.springframework.web.bind.annotation.PutMapping
import org.springframework.web.bind.annotation.RequestBody
import org.springframework.web.bind.annotation.RequestHeader
import org.springframework.web.bind.annotation.RestController
import org.springframework.web.bind.annotation.RestControllerAdvice
import java.time.Duration
import java.time.OffsetDateTime
import java.util.UUID
import java.util.concurrent.Callable
import java.util.concurrent.CountDownLatch
import java.util.concurrent.Executors

data class BookRequest(val memberId: Int, val classId: Int)
data class Switch(val on: Boolean)
data class Member(val id: Int, val name: String, val credits: Int)
data class Seat(val bookingId: Int, val memberId: Int, val name: String, val status: String)
data class ClassView(
    val id: Int, val title: String, val studio: String, val startsAt: OffsetDateTime,
    val capacity: Int, val creditCost: Int, val booked: Int, val lateCancel: Boolean, val seats: List<Seat>,
)
data class Sync(val partnerUp: Boolean, val pending: Int, val oldestWaitingSeconds: Long, val received: List<String>)
data class State(
    val classes: List<ClassView>, val members: List<Member>, val autoBook: Boolean,
    val sync: Sync, val traffic: Traffic, val alerts: List<String>,
)
data class Drill(val summary: String, val lines: List<String>)

const val SYNC_ALERT_SECONDS = 5L

@RestController
class Api(
    private val db: JdbcTemplate,
    private val bookings: BookingService,
    private val partner: PartnerStudio,
    private val metrics: Metrics,
    private val seed: Seed,
) {
    @GetMapping("/health")
    fun health(): Map<String, String> {
        db.queryForObject("SELECT 1", Int::class.java)
        return mapOf("status" to "ok")
    }

    @GetMapping("/api/state")
    fun state(): State {
        val seats = db.queryForList(
            "SELECT b.id, b.class_id, b.member_id, m.name, b.status FROM booking b JOIN member m ON m.id = b.member_id WHERE b.status <> 'CANCELLED' ORDER BY b.status, b.id",
        ).groupBy({ it["class_id"] as Int }, { Seat(it["id"] as Int, it["member_id"] as Int, it["name"] as String, it["status"] as String) })
        val now = OffsetDateTime.now()
        val classes = db.query("SELECT * FROM class_session ORDER BY id") { rs, _ ->
            val starts = rs.getObject("starts_at", OffsetDateTime::class.java)
            ClassView(
                rs.getInt("id"), rs.getString("title"), rs.getString("studio"), starts, rs.getInt("capacity"),
                rs.getInt("credit_cost"), rs.getInt("booked"), Duration.between(now, starts) < LATE_CANCEL_WINDOW,
                seats[rs.getInt("id")].orEmpty(),
            )
        }
        val members = db.query("SELECT * FROM member ORDER BY id") { rs, _ -> Member(rs.getInt("id"), rs.getString("name"), rs.getInt("credits")) }
        val pending = db.queryForObject("SELECT COUNT(*) FROM outbox WHERE delivered_at IS NULL", Int::class.java)!!
        val oldest = db.query("SELECT created_at FROM outbox WHERE delivered_at IS NULL ORDER BY id LIMIT 1") { rs, _ ->
            rs.getObject(1, OffsetDateTime::class.java)
        }.firstOrNull()?.let { Duration.between(it, now).seconds.coerceAtLeast(0) } ?: 0
        val traffic = metrics.traffic()
        val alerts = buildList {
            if (oldest >= SYNC_ALERT_SECONDS) add("Studio sync is behind: $pending update(s) waiting, the oldest for ${oldest}s.")
            if (traffic.serverErrors > 0) add("Booking API returned ${traffic.serverErrors} server error(s).")
        }
        return State(classes, members, bookings.autoBook, Sync(partner.up, pending, oldest, partner.recent()), traffic, alerts)
    }

    @PostMapping("/api/bookings")
    fun book(@RequestBody body: BookRequest, @RequestHeader("Idempotency-Key", required = false) key: String?): ResponseEntity<BookingResult> {
        if (key != null && (key.isBlank() || key.length > 80)) {
            throw BookingError(HttpStatus.BAD_REQUEST, "BAD_KEY", "Idempotency-Key must be 1 to 80 characters.")
        }
        val result = bookings.book(body.memberId, body.classId, key)
        return ResponseEntity.status(if (result.replayed) HttpStatus.OK else HttpStatus.CREATED).body(result)
    }

    @DeleteMapping("/api/bookings/{id}")
    fun cancel(@PathVariable id: Int): CancelResult = bookings.cancel(id)

    @PutMapping("/api/auto-book")
    fun autoBook(@RequestBody body: Switch) {
        bookings.autoBook = body.on
    }

    @PutMapping("/api/partner")
    fun partner(@RequestBody body: Switch) {
        partner.up = body.on
    }

    @PostMapping("/api/drills/last-spot")
    @Synchronized
    fun lastSpot(): Drill {
        db.queryForList("SELECT id FROM booking WHERE class_id = 3 AND status <> 'CANCELLED' ORDER BY status DESC, id DESC", Int::class.java)
            .forEach { bookings.cancel(it) }
        val names = db.query("SELECT id, name FROM member WHERE credits >= 5 ORDER BY id") { rs, _ -> rs.getInt(1) to rs.getString(2) }
        val pool = Executors.newFixedThreadPool(names.size.coerceAtLeast(1))
        val start = CountDownLatch(1)
        try {
            val calls = names.map { (id, name) ->
                pool.submit(Callable {
                    start.await()
                    "$name: ${runCatching { bookings.book(id, 3, null).status }.getOrElse { it.message }}"
                })
            }
            start.countDown()
            val lines = calls.map { it.get() }
            val won = lines.count { it.endsWith("BOOKED") }
            val waiting = lines.count { it.endsWith("WAITLISTED") }
            return Drill("${names.size} requests arrived together for 1 spot: $won booked, $waiting waitlisted.", lines)
        } finally {
            pool.shutdownNow()
        }
    }

    @PostMapping("/api/drills/retry")
    fun retry(@RequestBody body: BookRequest): Drill {
        val key = "drill-${UUID.randomUUID()}"
        val results = (1..3).map { bookings.book(body.memberId, body.classId, key) }
        val lines = results.mapIndexed { i, r -> "Attempt ${i + 1}: ${r.status}, booking ${r.bookingId}. ${r.message}" }
        return Drill("Sent 3 times with one Idempotency-Key: ${results.map { it.bookingId }.distinct().size} booking.", lines)
    }

    @PostMapping("/api/reset")
    fun reset() = seed.reset()
}

@RestControllerAdvice
class Errors {
    @ExceptionHandler(BookingError::class)
    fun booking(e: BookingError): ResponseEntity<Map<String, String?>> =
        ResponseEntity.status(e.status).body(mapOf("code" to e.code, "message" to e.message))
}
