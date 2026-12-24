package switchdesk;

import java.util.EnumMap;
import java.util.List;
import java.util.Map;

/** Every old record is in exactly one of same, accepted, editedSince, different and missing, so the counts must add up. */
public record Check(int oldCount, int newCount, int same, int accepted, int editedSince, int different, int missing, int extra,
                    Map<Cause, List<Difference>> causes) {

    public boolean ready() {
        return different == 0 && missing == 0 && extra == 0;
    }

    static final class Tally {
        private int old;
        private int fresh;
        private int same;
        private int accepted;
        private int edited;
        private int different;
        private int missing;
        private int extra;
        private final Map<Cause, List<Difference>> causes = new EnumMap<>(Cause.class);

        void same() { old++; fresh++; same++; }

        void accepted() { old++; fresh++; accepted++; }

        void edited() { old++; fresh++; edited++; }

        void different(List<Difference> found) {
            old++;
            fresh++;
            different++;
            found.forEach(this::add);
        }

        void missing(String id) {
            old++;
            missing++;
            add(new Difference(id, Cause.MISSING, "present", "not there"));
        }

        void extra(String id) {
            fresh++;
            extra++;
            add(new Difference(id, Cause.EXTRA, "not there", "present"));
        }

        private void add(Difference d) {
            causes.computeIfAbsent(d.cause(), c -> new java.util.ArrayList<>()).add(d);
        }

        Check result() {
            return new Check(old, fresh, same, accepted, edited, different, missing, extra, causes);
        }
    }
}
