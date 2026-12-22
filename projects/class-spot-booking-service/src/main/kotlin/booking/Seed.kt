package booking

import org.springframework.boot.ApplicationArguments
import org.springframework.boot.ApplicationRunner
import org.springframework.jdbc.core.JdbcTemplate
import org.springframework.stereotype.Component
import org.springframework.transaction.support.TransactionTemplate
import java.time.OffsetDateTime

@Component
class Seed(
    private val db: JdbcTemplate,
    private val tx: TransactionTemplate,
    private val bookings: BookingService,
    private val outbox: Outbox,
    private val partner: PartnerStudio,
    private val metrics: Metrics,
) : ApplicationRunner {
    override fun run(args: ApplicationArguments) = reset()

    fun reset() {
        synchronized(outbox) {
            tx.executeWithoutResult {
                for (table in listOf("outbox", "idempotency_key", "booking", "class_session", "member")) db.update("DELETE FROM $table")
                listOf("Ava" to 30, "Ben" to 24, "Cho" to 20, "Dev" to 18, "Eli" to 16, "Fay" to 14, "Gus" to 12, "Hana" to 3)
                    .forEachIndexed { i, (name, credits) -> db.update("INSERT INTO member VALUES (?, ?, ?)", i + 1, name, credits) }
                val now = OffsetDateTime.now().withSecond(0).withNano(0)
                session(1, "Reformer Pilates", "Northside Studio", now.plusHours(26), 2, 8)
                session(2, "Spin 45", "Harbor Cycle", now.plusHours(3), 12, 6)
                session(3, "Sunrise Yoga", "Maple Room", now.plusHours(40), 1, 5)
                session(4, "Boxing Basics", "Eastside Gym", now.plusHours(50), 10, 7)
            }
            bookings.autoBook = true
            partner.up = true
            bookings.book(1, 1, null)
            bookings.book(2, 1, null)
            bookings.book(3, 1, null)
            bookings.book(4, 2, null)
            outbox.deliver()
            db.update("DELETE FROM outbox")
            partner.clear()
            metrics.clear()
        }
    }

    private fun session(id: Int, title: String, studio: String, startsAt: OffsetDateTime, capacity: Int, cost: Int) {
        db.update(
            "INSERT INTO class_session (id, title, studio, starts_at, capacity, credit_cost) VALUES (?, ?, ?, ?, ?, ?)",
            id, title, studio, startsAt, capacity, cost,
        )
    }
}
