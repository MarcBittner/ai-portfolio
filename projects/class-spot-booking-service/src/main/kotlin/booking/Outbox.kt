package booking

import org.slf4j.LoggerFactory
import org.springframework.jdbc.core.JdbcTemplate
import org.springframework.scheduling.annotation.Scheduled
import org.springframework.stereotype.Component
import java.time.OffsetDateTime

/** Stands in for the studio's own booking system, which is a separate service in real life. */
@Component
class PartnerStudio {
    @Volatile
    var up = true
    private val received = mutableListOf<String>()

    @Synchronized
    fun receive(event: String) {
        check(up) { "partner studio system is unavailable" }
        received.add(event)
        if (received.size > 20) received.removeAt(0)
    }

    @Synchronized
    fun recent(): List<String> = received.reversed()

    @Synchronized
    fun clear() = received.clear()
}

@Component
class Outbox(private val db: JdbcTemplate, private val partner: PartnerStudio) {
    private val log = LoggerFactory.getLogger(Outbox::class.java)

    /** Call inside the booking transaction, so the event and the booking commit or roll back together. */
    fun add(event: String) {
        val now = OffsetDateTime.now()
        db.update("INSERT INTO outbox (event, created_at, next_attempt_at) VALUES (?, ?, ?)", event, now, now)
    }

    @Scheduled(fixedDelay = 500)
    @Synchronized
    fun deliver() {
        val due = db.queryForList(
            "SELECT id, event, attempts FROM outbox WHERE delivered_at IS NULL AND next_attempt_at <= ? ORDER BY id LIMIT 50",
            OffsetDateTime.now(),
        )
        for (row in due) {
            val attempts = (row["attempts"] as Int) + 1
            try {
                partner.receive(row["event"] as String)
                db.update("UPDATE outbox SET delivered_at = ?, attempts = ? WHERE id = ?", OffsetDateTime.now(), attempts, row["id"])
            } catch (e: IllegalStateException) {
                val wait = minOf(1L shl minOf(attempts, 3), 8L)
                db.update("UPDATE outbox SET attempts = ?, next_attempt_at = ? WHERE id = ?", attempts, OffsetDateTime.now().plusSeconds(wait), row["id"])
                log.warn("partner_delivery_failed outbox_id={} attempt={} retry_in_s={}", row["id"], attempts, wait)
            }
        }
    }
}
