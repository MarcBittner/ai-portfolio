package booking

import org.springframework.dao.DuplicateKeyException
import org.springframework.http.HttpStatus
import org.springframework.jdbc.core.JdbcTemplate
import org.springframework.stereotype.Service
import org.springframework.transaction.support.TransactionTemplate
import java.time.Duration
import java.time.OffsetDateTime

class BookingError(val status: HttpStatus, val code: String, message: String) : RuntimeException(message)

data class BookingResult(val bookingId: Int, val status: String, val replayed: Boolean, val message: String)
data class CancelResult(val refunded: Int, val promoted: String?, val message: String)

private data class Session(val id: Int, val title: String, val startsAt: OffsetDateTime, val capacity: Int, val cost: Int, val booked: Int)

val LATE_CANCEL_WINDOW: Duration = Duration.ofHours(12)

@Service
class BookingService(
    private val db: JdbcTemplate,
    private val tx: TransactionTemplate,
    private val outbox: Outbox,
) {
    @Volatile
    var autoBook = true

    fun book(memberId: Int, classId: Int, requestKey: String?): BookingResult =
        try {
            tx.execute { bookInTransaction(memberId, classId, requestKey) }!!
        } catch (e: DuplicateKeyException) {
            // A concurrent request with the same key committed first: answer with its result.
            requestKey?.let { replay(it, memberId, classId) }
                ?: throw BookingError(HttpStatus.CONFLICT, "ALREADY_BOOKED", "This member already holds a place in this class.")
        }

    private fun bookInTransaction(memberId: Int, classId: Int, requestKey: String?): BookingResult {
        // Every write locks the class row first, so changes to one class run one at a time.
        val session = lock(classId)
        if (requestKey != null) replay(requestKey, memberId, classId)?.let { return it }
        val member = memberName(memberId)
        val live = db.queryForObject(
            "SELECT COUNT(*) FROM booking WHERE class_id = ? AND member_id = ? AND status <> 'CANCELLED'",
            Int::class.java, classId, memberId,
        )!!
        if (live > 0) throw BookingError(HttpStatus.CONFLICT, "ALREADY_BOOKED", "$member already holds a place in ${session.title}.")

        val status = if (session.booked < session.capacity) "BOOKED" else "WAITLISTED"
        if (status == "BOOKED") {
            if (!charge(memberId, session.cost)) {
                throw BookingError(HttpStatus.UNPROCESSABLE_ENTITY, "NOT_ENOUGH_CREDITS", "$member needs ${session.cost} credits for ${session.title}.")
            }
            db.update("UPDATE class_session SET booked = booked + 1 WHERE id = ?", classId)
        }
        db.update("INSERT INTO booking (class_id, member_id, status) VALUES (?, ?, ?)", classId, memberId, status)
        val id = db.queryForObject(
            "SELECT id FROM booking WHERE class_id = ? AND member_id = ? AND status <> 'CANCELLED'",
            Int::class.java, classId, memberId,
        )!!
        if (requestKey != null) {
            db.update("INSERT INTO idempotency_key VALUES (?, ?, ?, ?)", requestKey, classId, memberId, id)
        }
        if (status == "BOOKED") outbox.add("$member booked ${session.title}")
        val message = if (status == "BOOKED") "$member is booked into ${session.title}."
        else "${session.title} is full. $member joined the waitlist."
        return BookingResult(id, status, false, message)
    }

    private fun replay(requestKey: String, memberId: Int, classId: Int): BookingResult? {
        val row = db.queryForList(
            "SELECT k.class_id, k.member_id, b.id, b.status FROM idempotency_key k JOIN booking b ON b.id = k.booking_id WHERE k.request_key = ?",
            requestKey,
        ).firstOrNull() ?: return null
        if (row["class_id"] != classId || row["member_id"] != memberId) {
            throw BookingError(HttpStatus.UNPROCESSABLE_ENTITY, "KEY_REUSED", "This Idempotency-Key belongs to a different request.")
        }
        return BookingResult(row["id"] as Int, row["status"] as String, true, "Same request seen before. Nothing was booked or charged again.")
    }

    fun cancel(bookingId: Int, now: OffsetDateTime = OffsetDateTime.now()): CancelResult = tx.execute {
        val classId = db.queryForList("SELECT class_id FROM booking WHERE id = ?", Int::class.java, bookingId).firstOrNull()
            ?: throw BookingError(HttpStatus.NOT_FOUND, "NO_SUCH_BOOKING", "There is no booking $bookingId.")
        val session = lock(classId)
        val row = db.queryForMap("SELECT member_id, status FROM booking WHERE id = ?", bookingId)
        val memberId = row["member_id"] as Int
        val status = row["status"] as String
        if (status == "CANCELLED") throw BookingError(HttpStatus.CONFLICT, "ALREADY_CANCELLED", "That booking is already cancelled.")
        db.update("UPDATE booking SET status = 'CANCELLED' WHERE id = ?", bookingId)
        val member = memberName(memberId)
        if (status == "WAITLISTED") return@execute CancelResult(0, null, "$member left the waitlist.")

        db.update("UPDATE class_session SET booked = booked - 1 WHERE id = ?", classId)
        val late = Duration.between(now, session.startsAt) < LATE_CANCEL_WINDOW
        val refund = if (late) 0 else session.cost
        db.update("UPDATE member SET credits = credits + ? WHERE id = ?", refund, memberId)
        outbox.add("$member cancelled ${session.title}")
        val promoted = if (autoBook) promote(session) else null
        val money = if (late) "Late cancel: no credits back." else "$refund credits returned."
        val next = promoted?.let { " $it was booked from the waitlist." } ?: ""
        CancelResult(refund, promoted, "$member cancelled. $money$next")
    }!!

    private fun promote(session: Session): String? {
        val waiting = db.queryForList(
            "SELECT id, member_id FROM booking WHERE class_id = ? AND status = 'WAITLISTED' ORDER BY id", session.id,
        )
        for (row in waiting) {
            val memberId = row["member_id"] as Int
            if (!charge(memberId, session.cost)) continue
            db.update("UPDATE booking SET status = 'BOOKED' WHERE id = ?", row["id"])
            db.update("UPDATE class_session SET booked = booked + 1 WHERE id = ?", session.id)
            val name = memberName(memberId)
            outbox.add("$name booked ${session.title} from the waitlist")
            return name
        }
        return null
    }

    private fun charge(memberId: Int, cost: Int): Boolean =
        db.update("UPDATE member SET credits = credits - ? WHERE id = ? AND credits >= ?", cost, memberId, cost) == 1

    private fun memberName(memberId: Int): String =
        db.queryForList("SELECT name FROM member WHERE id = ?", String::class.java, memberId).firstOrNull()
            ?: throw BookingError(HttpStatus.NOT_FOUND, "NO_SUCH_MEMBER", "There is no member $memberId.")

    private fun lock(classId: Int): Session =
        db.query(
            "SELECT id, title, starts_at, capacity, credit_cost, booked FROM class_session WHERE id = ? FOR UPDATE",
            { rs, _ ->
                Session(
                    rs.getInt("id"), rs.getString("title"), rs.getObject("starts_at", OffsetDateTime::class.java),
                    rs.getInt("capacity"), rs.getInt("credit_cost"), rs.getInt("booked"),
                )
            },
            classId,
        ).firstOrNull() ?: throw BookingError(HttpStatus.NOT_FOUND, "NO_SUCH_CLASS", "There is no class $classId.")
}
