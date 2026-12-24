package ringcheck.shadow;

import com.fasterxml.jackson.annotation.JsonInclude;
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.time.Instant;
import java.util.List;
import org.springframework.stereotype.Component;
import ringcheck.core.Alarm;
import ringcheck.core.ClockRule;
import ringcheck.core.Document;
import ringcheck.core.Held;
import ringcheck.core.RingAt;

/** The JSON on the wire, in the shape of shadow documents. */
@Component
public class Messages {
    @JsonInclude(JsonInclude.Include.NON_EMPTY)
    record Desired(List<Alarm> alarms, ClockRule clock, List<RingAt> ringAt, Instant ringAtFrom, Instant ringAtUntil) {}

    record Delta(int version, Desired state) {}

    record Reported(Held reported) {}

    public record Report(long session, Reported state) {
        public Held held() {
            return state.reported();
        }
    }

    public record Presence(long session, boolean online) {}

    private final ObjectMapper json;

    Messages(ObjectMapper json) {
        this.json = json;
    }

    public String delta(Document d) {
        return write(new Delta(d.version(), new Desired(d.alarms(), d.clock(), d.ringAt(), d.ringAtFrom(), d.ringAtUntil())));
    }

    public Document readDelta(String text) {
        Delta d = read(text, Delta.class);
        return new Document(d.version(), d.state().alarms(), d.state().clock(), d.state().ringAt(), d.state().ringAtFrom(), d.state().ringAtUntil());
    }

    public String report(long session, Held held) {
        return write(new Report(session, new Reported(held)));
    }

    public String write(Object value) {
        try {
            return json.writeValueAsString(value);
        } catch (JsonProcessingException e) {
            throw new IllegalStateException(e);
        }
    }

    public <T> T read(String text, Class<T> type) {
        try {
            return json.readValue(text, type);
        } catch (JsonProcessingException e) {
            throw new IllegalArgumentException("Unreadable " + type.getSimpleName() + ": " + e.getOriginalMessage(), e);
        }
    }
}
