package demo.flow.app;

import demo.flow.engine.Side;
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

/** One line of sight: every step of every message, on either platform, under its Message-ID. */
public final class Trace {

    private static final int LIMIT = 2000;

    /**
     * @param where where the message is after this step
     * @param who   who has to act now, or "nobody"
     */
    public record Step(String at, String messageId, String documentNumber, Side side, String what, String where,
            String who) {
    }

    private final List<Step> steps = new ArrayList<>();

    public synchronized void add(String messageId, String documentNumber, Side side, String what, String where,
            String who) {
        if (steps.size() == LIMIT) {
            steps.remove(0);
        }
        steps.add(new Step(Instant.now().truncatedTo(ChronoUnit.MILLIS).toString(), messageId, documentNumber,
                side, what, where, who));
    }

    /** All steps of every message that carried this document number or Message-ID. */
    public synchronized List<Step> search(String query) {
        Set<String> ids = new HashSet<>();
        for (Step step : steps) {
            if (step.documentNumber().equalsIgnoreCase(query) || step.messageId().equalsIgnoreCase(query)) {
                ids.add(step.messageId());
            }
        }
        return steps.stream().filter(step -> ids.contains(step.messageId())).toList();
    }

    public synchronized void clear() {
        steps.clear();
    }
}
