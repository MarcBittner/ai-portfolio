package labfeed;

import java.util.List;

/** Names the cause from what the broker, the logs and the database report, never from the chosen fault. */
final class Diagnosis {
    enum Cause { HEALTHY, BAD_RECORD, CONSUMER_DOWN, DATABASE_BLOCKED, UNKNOWN }

    /** A partition has stopped when it has work waiting and its committed position has not changed for this long. */
    static final long STILL_SECONDS = 4;

    record Partition(int partition, long lag, long committed, long stillSeconds) {
        boolean stuck() {
            return lag > 0 && stillSeconds >= STILL_SECONDS;
        }
    }

    record Evidence(List<Partition> partitions, int members, Long failedOffset, Integer failedPartition, boolean databaseBlocked) {}

    static Cause of(Evidence e) {
        boolean waiting = e.partitions().stream().anyMatch(p -> p.lag() > 0);
        if (e.members() == 0 && waiting) {
            return Cause.CONSUMER_DOWN;
        }
        if (e.partitions().stream().noneMatch(Partition::stuck)) {
            return Cause.HEALTHY;
        }
        if (e.databaseBlocked()) {
            return Cause.DATABASE_BLOCKED;
        }
        boolean atFailure = e.partitions().stream().anyMatch(p -> p.stuck()
                && e.failedPartition() != null && p.partition() == e.failedPartition() && p.committed() == e.failedOffset());
        return atFailure ? Cause.BAD_RECORD : Cause.UNKNOWN;
    }
}
