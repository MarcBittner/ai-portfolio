package outagereview;

import java.util.List;
import java.util.Map;
import java.util.Optional;

/** What the three files say, in one record. Two designs with equal values behave the same. */
public record Design(
        int intervalS, boolean onClock, int uploadMax, int buffer, int retryBaseS, int retryMaxS, boolean jitter,
        int throttleRate, int throttleBurst,
        int visibilityS, int retentionS, int maxReceives, int dlqRetentionS,
        int functionTimeoutS, int reservedConcurrency, int batchSize, int windowS, int maxConcurrency, boolean partialBatch,
        String dbClass, int maxConnections, boolean proxy,
        StoreSql.Once once, boolean bulk) {

    /** Stands for "not set" in limits where AWS then applies none. */
    public static final int NONE = 0;
    /** Lambda's default account quota for concurrent executions in one region. */
    public static final int ACCOUNT_CONCURRENCY = 1000;

    public int workerCap() {
        int cap = ACCOUNT_CONCURRENCY;
        if (reservedConcurrency != NONE) cap = Math.min(cap, reservedConcurrency);
        if (maxConcurrency != NONE) cap = Math.min(cap, maxConcurrency);
        return cap;
    }

    public int freeConnections(Facts f) { return Math.max(0, maxConnections - f.otherConnections()); }

    /** How long a message can fail before the queue gives up on it. */
    public long survivesS() {
        return maxReceives == NONE ? retentionS : Math.min((long) (maxReceives - 1) * visibilityS, retentionS);
    }

    public double bufferMinutes() { return buffer * (double) intervalS / 60; }

    public double rowMs(Facts f) { return bulk ? f.bulkRowMs() : f.rowMs(); }

    /** The load test measured one class. Write rate is scaled by vCPUs, memory alone adds none. */
    public double rowsPerSecond(Facts f) {
        double measured = bulk ? f.bulkRowsPerSec() : f.rowsPerSec();
        return measured * DbClass.of(dbClass).orElseThrow().vcpus() / DbClass.of(f.loadTestClass()).orElseThrow().vcpus();
    }

    /** A design with where each value came from: a line of a file, or the AWS default when the file is silent. */
    public record Read(Design design, Map<String, Integer> lines, List<String> defaults) {
        public Optional<String> where(String key) {
            Integer line = lines.get(key);
            if (line == null) return Optional.empty();
            String file = key.startsWith("sql.") ? Files3.SQL : key.startsWith("fw.") ? Files3.FIRMWARE : Files3.TERRAFORM;
            return Optional.of(file + ":" + line);
        }
    }
}
