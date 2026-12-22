package portal;

import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import java.time.Instant;

@Entity
public class AccessEntry {
    @Id @GeneratedValue(strategy = GenerationType.IDENTITY) Long id;
    Long orderId;
    String actor;
    String action;
    Instant happenedAt;

    protected AccessEntry() {}

    AccessEntry(long orderId, String actor, String action, Instant at) {
        this.orderId = orderId;
        this.actor = actor;
        this.action = action;
        this.happenedAt = at;
    }
}
