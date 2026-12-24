package outagereview;

final class Fixtures {
    /** 40 free connections, 100 ms per batch of ten, a database that is never the limit. */
    static final Facts FACTS = new Facts(10, 1000, 45, 10, 60, 72, 100, 0, 0, 1_000_000, 1_000_000, "db.t4g.micro", false);

    static final Design DESIGN = new Design(30, false, 1, 200, 1, 1, false, 100_000, 100_000,
            30, 345_600, 3, 1_209_600, 30, 0, 10, 0, 0, true, "db.t4g.micro", 112, false, StoreSql.Once.YES, true);

    static Facts fleet(int devices) { return FACTS.withFleet(devices); }

    static Design buffer(int readings) { return copy(DESIGN, readings, 30, 3, 0, 1, 1, false, false, 100_000, 100_000); }

    static Design redrive(int visibility, int receives) { return copy(DESIGN, 200, visibility, receives, 0, 1, 1, false, false, 100_000, 100_000); }

    static Design cap(int workers) { return copy(DESIGN, 200, 30, 3, workers, 1, 1, false, false, 100_000, 100_000); }

    static Design gateway(boolean onClock, boolean jitter, int rate, int burst) {
        return copy(DESIGN, 200, 30, 3, 40, 5, 60, onClock, jitter, rate, burst);
    }

    static Design withCap(Design d, int cap) {
        return copy(d, d.buffer(), d.visibilityS(), d.maxReceives(), cap, d.retryBaseS(), d.retryMaxS(), d.onClock(), d.jitter(),
                d.throttleRate(), d.throttleBurst());
    }

    private static Design copy(Design d, int buffer, int visibility, int receives, int cap, int base, int max,
                               boolean onClock, boolean jitter, int rate, int burst) {
        return new Design(d.intervalS(), onClock, d.uploadMax(), buffer, base, max, jitter, rate, burst, visibility, d.retentionS(),
                receives, d.dlqRetentionS(), d.functionTimeoutS(), d.reservedConcurrency(), d.batchSize(), d.windowS(), cap,
                d.partialBatch(), d.dbClass(), d.maxConnections(), d.proxy(), d.once(), d.bulk());
    }

    static Files3 sample(String folder) { return Samples.files(folder); }

    private Fixtures() {}
}
