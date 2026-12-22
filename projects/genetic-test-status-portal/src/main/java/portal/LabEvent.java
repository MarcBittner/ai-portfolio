package portal;

import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import java.time.Instant;

@Entity
public class LabEvent {
    @Id String eventId;
    Long orderId;
    String type;
    int sampleNo;
    String outcome;
    Instant receivedAt;

    protected LabEvent() {}

    LabEvent(String eventId, long orderId, EventType type, int sampleNo, String outcome, Instant at) {
        this.eventId = eventId;
        this.orderId = orderId;
        this.type = type.name();
        this.sampleNo = sampleNo;
        this.outcome = outcome;
        this.receivedAt = at;
    }
}
