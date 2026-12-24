package drift.rig;

import drift.rule.Held;

import java.time.Instant;
import java.time.LocalDateTime;
import java.time.temporal.ChronoUnit;
import java.util.ArrayList;
import java.util.List;

/**
 * The alarm loop of a device: once a minute it looks at its own clock and nothing else.
 * It deliberately uses none of the prediction code, so running the night can prove a prediction wrong.
 */
public class Firmware {
    private final Held held;

    public Firmware(Held held) {
        this.held = held;
    }

    public List<Instant> run(Instant from, Instant to) {
        List<Instant> rings = new ArrayList<>();
        LocalDateTime before = LocalDateTime.ofInstant(from, held.clock());
        for (Instant t = from.plus(1, ChronoUnit.MINUTES); !t.isAfter(to); t = t.plus(1, ChronoUnit.MINUTES)) {
            LocalDateTime face = LocalDateTime.ofInstant(t, held.clock());
            LocalDateTime alarm = face.toLocalDate().atTime(held.wake());
            boolean reached = before.isBefore(alarm) && !face.isBefore(alarm);
            if (reached && held.on() && held.days().contains(face.getDayOfWeek()) && !secondPass(face, t)) {
                rings.add(t);
            }
            before = face;
        }
        return rings;
    }

    private boolean secondPass(LocalDateTime face, Instant t) {
        var rules = held.clock().getRules();
        var valid = rules.getValidOffsets(face);
        return valid.size() == 2 && rules.getOffset(t).equals(valid.get(1));
    }
}
