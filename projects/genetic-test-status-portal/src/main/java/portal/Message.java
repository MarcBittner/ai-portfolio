package portal;

import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import java.time.Instant;

/** Outbox row: written in the same transaction as the status change, sent afterwards. */
@Entity
public class Message {
    @Id @GeneratedValue(strategy = GenerationType.IDENTITY) Long id;
    Long orderId;
    String body;
    Instant createdAt;
    Instant sentAt;

    protected Message() {}

    Message(long orderId, String body, Instant at) {
        this.orderId = orderId;
        this.body = body;
        this.createdAt = at;
    }
}
