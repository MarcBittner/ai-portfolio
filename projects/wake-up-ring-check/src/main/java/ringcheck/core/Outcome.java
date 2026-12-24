package ringcheck.core;

import java.time.Instant;

/** One wake-up tonight. promised is null when the customer wants silence, actual is null when the device stays silent. */
public record Outcome(String alarmId, Instant promised, Instant actual, Verdict verdict) {
    public enum Verdict { SILENT, LATE, UNWANTED, EARLY, ON_TIME }

    public boolean wrong() {
        return verdict != Verdict.ON_TIME;
    }

    /** The customer expects a ring that the device will not give in time. */
    public boolean needsBackup() {
        return wrong() && promised != null;
    }

    /** The device rings while the customer should still be asleep. */
    public boolean needsWarning() {
        return verdict == Verdict.UNWANTED || verdict == Verdict.EARLY;
    }
}
