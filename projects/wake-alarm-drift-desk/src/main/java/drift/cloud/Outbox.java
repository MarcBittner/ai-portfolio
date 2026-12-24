package drift.cloud;

import com.fasterxml.jackson.databind.ObjectMapper;
import drift.link.Broker;
import drift.link.Link;
import drift.link.Presence;
import drift.link.Report;
import jakarta.annotation.PreDestroy;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

/** Carries messages between the desk's database and the broker. */
@Component
class Outbox {
    private final Desk desk;
    private final Link link;

    Outbox(Broker broker, ObjectMapper json, Desk desk) {
        this.desk = desk;
        link = new Link(broker, "cloud", json);
        link.listen("reported", Report.class, desk::onReport);
        link.listen("presence", Presence.class, desk::onPresence);
    }

    @Scheduled(fixedDelay = 100)
    void sendDue() {
        for (String id : desk.due(System.currentTimeMillis())) {
            desk.nextTry(id, System.currentTimeMillis()).ifPresent(out -> link.send(out.run(), id, "desired", out.message()));
        }
    }

    @PreDestroy
    void stop() throws Exception {
        link.close();
    }
}
