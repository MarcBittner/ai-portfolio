package outagereview;

/**
 * The queue, the function and the database, one second at a time. Messages are amounts, not objects:
 * bucket k holds messages that were received k times and failed each time.
 */
final class StoreStage {
    static final int START_WORKERS = 5;
    /** SQS event sources add up to 300 concurrent executions a minute. */
    static final int WORKERS_ADDED_PER_S = 5;
    static final double IN_FLIGHT_LIMIT = 120_000;

    private final Design d;
    private final int connections;
    private final double fixedS;
    private final double rowS;
    private final double rowsPerSecond;
    private final int limit;
    private final int buckets;
    private final double[] visible;
    private final double[] visibleRows;
    private final double[][] hidden;
    private final double[][] hiddenRows;
    private int ramp;

    private double inFlight;
    double waitingRows;
    double storedRows;
    double parkedRows;
    double refusedCalls;
    double timedOutCalls;
    int peakWorkers;

    StoreStage(Design d, Facts f) {
        this(d, f, START_WORKERS);
    }

    StoreStage(Design d, Facts f, int startWorkers) {
        this.d = d;
        connections = d.freeConnections(f);
        fixedS = f.batchFixedMs() / 1000.0;
        rowS = d.rowMs(f) / 1000.0;
        rowsPerSecond = d.rowsPerSecond(f);
        limit = d.workerCap();
        ramp = Math.min(limit, startWorkers);
        // Without a dead-letter queue a message is retried until it expires, so the count does not matter.
        buckets = d.maxReceives() == Design.NONE ? 1 : d.maxReceives();
        visible = new double[buckets];
        visibleRows = new double[buckets];
        int ring = Math.max(1, d.visibilityS()) + 1;
        hidden = new double[ring][];
        hiddenRows = new double[ring][];
    }

    void add(double messages, double rows) {
        visible[0] += messages;
        visibleRows[0] += rows;
        waitingRows += rows;
    }

    void second(int t, boolean databaseDown) {
        release(t);
        double messages = sum(visible);
        if (messages < 1e-9) {
            ramp = Math.max(Math.min(START_WORKERS, limit), ramp - WORKERS_ADDED_PER_S);
            return;
        }
        double rowsPerBatch = d.batchSize() * sum(visibleRows) / messages;
        double batchS = fixedS + rowsPerBatch * rowS;
        int need = (int) Math.min(limit, Math.max(1, Math.ceil(messages * batchS / d.batchSize() - 1e-6)));
        int workers = Math.min(need, ramp);
        peakWorkers = Math.max(peakWorkers, workers);

        double okBatches = 0;
        double refused = 0;
        double timedOut = 0;
        if (databaseDown) {
            refused = workers / batchS;
        } else {
            int connected = Math.min(workers, connections);
            double slowS = connected == 0 ? batchS : Math.max(batchS, connected * rowsPerBatch / rowsPerSecond);
            if (slowS > d.functionTimeoutS()) timedOut = connected / (double) d.functionTimeoutS();
            else okBatches = connected / slowS;
            int without = workers - connected;
            if (!d.proxy()) {
                refused = without / batchS;
            } else if (connected == 0 || slowS * workers / connected > d.functionTimeoutS()) {
                // Behind the proxy a call waits its turn, and gives up when the function runs out of time.
                timedOut += Math.max(0, workers / (double) d.functionTimeoutS() - okBatches - timedOut);
            }
        }
        double wanted = (okBatches + refused + timedOut) * d.batchSize();
        double room = Math.max(0, IN_FLIGHT_LIMIT - inFlight);
        double scale = wanted == 0 ? 0 : Math.min(1, Math.min(messages, room) / wanted);
        double okShare = okBatches * d.batchSize() * scale / messages;
        double failShare = (refused + timedOut) * d.batchSize() * scale / messages;
        refusedCalls += databaseDown ? 0 : refused * scale;
        timedOutCalls += timedOut * scale;
        move(t, okShare, failShare);

        boolean more = need > workers;
        ramp = more ? Math.min(limit, ramp + WORKERS_ADDED_PER_S)
                : Math.max(Math.min(START_WORKERS, limit), Math.max(need, ramp - WORKERS_ADDED_PER_S));
    }

    private void move(int t, double okShare, double failShare) {
        int slot = (t + Math.max(1, d.visibilityS())) % hidden.length;
        if (failShare > 0 && hidden[slot] == null) {
            hidden[slot] = new double[buckets];
            hiddenRows[slot] = new double[buckets];
        }
        double keep = Math.max(0, 1 - okShare - failShare);
        for (int k = 0; k < buckets; k++) {
            double rows = visibleRows[k];
            if (rows == 0) continue;
            storedRows += rows * okShare;
            waitingRows -= rows * okShare;
            if (failShare > 0) {
                hidden[slot][k] += visible[k] * failShare;
                hiddenRows[slot][k] += rows * failShare;
                inFlight += visible[k] * failShare;
            }
            visible[k] *= keep;
            visibleRows[k] *= keep;
        }
    }

    private void release(int t) {
        int slot = t % hidden.length;
        double[] back = hidden[slot];
        if (back == null) return;
        for (int k = 0; k < buckets; k++) {
            inFlight -= back[k];
            if (d.maxReceives() == Design.NONE) {
                visible[k] += back[k];
                visibleRows[k] += hiddenRows[slot][k];
            } else if (k + 1 >= d.maxReceives()) {
                parkedRows += hiddenRows[slot][k];
                waitingRows -= hiddenRows[slot][k];
            } else {
                visible[k + 1] += back[k];
                visibleRows[k + 1] += hiddenRows[slot][k];
            }
        }
        hidden[slot] = null;
        hiddenRows[slot] = null;
    }

    private static double sum(double[] a) {
        double s = 0;
        for (double v : a) s += v;
        return s;
    }
}
