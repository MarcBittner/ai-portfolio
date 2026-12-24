package drift.rule;

import java.time.Instant;

/** Everything known about one device: the saved alarm, the last report, and whether the device can be reached. */
public record Situation(Routine saved, long savedRevision, Held held, long highestReported, boolean online, Instant now,
                        boolean bothChanged) {
}
