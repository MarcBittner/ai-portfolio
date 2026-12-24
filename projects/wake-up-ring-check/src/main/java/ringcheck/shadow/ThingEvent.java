package ringcheck.shadow;

import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import java.time.Instant;

@Entity
class ThingEvent {
    @Id @GeneratedValue(strategy = GenerationType.IDENTITY) Long id;
    String thing;
    Instant at;
    String text;

    protected ThingEvent() {}

    ThingEvent(String thing, String text) {
        this.thing = thing;
        this.at = Instant.now();
        this.text = text.length() > 300 ? text.substring(0, 300) : text;
    }
}
