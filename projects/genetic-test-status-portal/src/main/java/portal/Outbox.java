package portal;

import java.time.Clock;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Transactional;

/** Stands in for the queue publisher; nothing leaves the service. */
@Component
public class Outbox {
    private final Messages messages;
    private final Clock clock;

    Outbox(Messages messages, Clock clock) {
        this.messages = messages;
        this.clock = clock;
    }

    @Scheduled(fixedDelay = 1000)
    @Transactional
    public void send() {
        messages.findBySentAtIsNull().forEach(m -> m.sentAt = clock.instant());
    }
}
