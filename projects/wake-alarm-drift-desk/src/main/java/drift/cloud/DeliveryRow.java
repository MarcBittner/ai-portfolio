package drift.cloud;

import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

/**
 * The outbox: at most one row per device. It says that the device must be brought up to date, not with what,
 * so every try carries the newest revision and two edits can never overtake each other.
 */
@Entity
@Table(name = "delivery")
public class DeliveryRow {
    public enum State { QUEUED, SENT, CONFIRMED, WAITING }

    @Id
    String deviceId;
    @Enumerated(EnumType.STRING)
    State state;
    int tries;
    long nextTryMillis;

    boolean active() {
        return state == State.QUEUED || state == State.SENT;
    }
}
