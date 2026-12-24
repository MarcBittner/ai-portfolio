package ringcheck.core;

import java.time.Instant;

public record RingAt(String id, Instant at) {
    public RingAt {
        if (id == null || at == null) throw new BadInput("Every ringAt entry needs an id and an instant such as 2027-03-14T10:30:00Z.");
    }
}
