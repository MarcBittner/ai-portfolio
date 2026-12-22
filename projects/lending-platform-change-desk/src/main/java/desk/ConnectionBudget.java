package desk;

/** Arithmetic model of Cloud Run instances sharing one Cloud SQL (PostgreSQL) connection limit. */
public final class ConnectionBudget {
    /** Slots kept free for migrations, admin sessions and PostgreSQL's own reserved connections. */
    static final int RESERVED = 10;
    static final int REQUESTS_PER_INSTANCE = 80;
    static final int QUERY_MILLIS = 25;

    public record Spike(int maxInstances, int poolSize, int maxConnections, int repaymentsPerSecond) {}

    public record Outcome(int instances, int connectionsWanted, int connectionsAvailable, int instancesWithoutDb,
                          int failedPerSecond, int queuedPerSecond, int safePoolSize, boolean healthy, String rootCause) {}

    public static int usable(int maxConnections) {
        return Math.max(0, maxConnections - RESERVED);
    }

    public static int safePoolSize(int maxInstances, int maxConnections) {
        return usable(maxConnections) / maxInstances;
    }

    public static Outcome replay(Spike s) {
        int instances = Math.min(s.maxInstances(),
                Math.max(1, (s.repaymentsPerSecond() + REQUESTS_PER_INSTANCE - 1) / REQUESTS_PER_INSTANCE));
        int wanted = instances * s.poolSize();
        int available = usable(s.maxConnections());
        int connected = Math.min(instances, available / s.poolSize());
        int without = instances - connected;
        int failed = s.repaymentsPerSecond() * without / instances;
        int capacity = connected * s.poolSize() * 1000 / QUERY_MILLIS;
        int queued = Math.max(0, s.repaymentsPerSecond() - failed - capacity);
        boolean healthy = failed == 0 && queued == 0;
        String cause;
        if (without > 0) {
            cause = instances + " instances each open " + s.poolSize() + " connections (" + wanted
                    + "), but the database has " + available + " free. " + without
                    + " instances cannot connect and their repayments fail.";
        } else if (queued > 0) {
            cause = "The pools are too small for the traffic: " + wanted + " connections serve " + capacity
                    + " repayments a second, " + s.repaymentsPerSecond() + " arrive.";
        } else {
            cause = "Every instance connects (" + wanted + " of " + available + " connections) and keeps up.";
        }
        return new Outcome(instances, wanted, available, without, failed, queued,
                safePoolSize(s.maxInstances(), s.maxConnections()), healthy, cause);
    }

    private ConnectionBudget() {}
}
