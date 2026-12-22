package desk;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import java.time.Instant;

/** Written in the same transaction as the enrollment, delivered afterwards. */
@Entity
class OutboxEvent {
    static final int MAX_ATTEMPTS = 3;

    enum Status { PENDING, DELIVERED, PARKED }

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    Long id;
    @Column(unique = true)
    String idempotencyKey;
    String summary;
    Status status = Status.PENDING;
    int attempts;
    Instant nextAttempt = Instant.now();

    protected OutboxEvent() {
    }

    OutboxEvent(String idempotencyKey, String summary) {
        this.idempotencyKey = idempotencyKey;
        this.summary = summary;
    }

    void attempt(boolean downstreamUp, Instant now) {
        attempts++;
        if (downstreamUp) {
            status = Status.DELIVERED;
        } else if (attempts >= MAX_ATTEMPTS) {
            status = Status.PARKED;
        } else {
            nextAttempt = now.plusSeconds(1L << attempts);
        }
    }

    void replay(Instant now) {
        status = Status.PENDING;
        attempts = 0;
        nextAttempt = now;
    }
}
