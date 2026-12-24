package outagereview;

import java.util.Optional;

/** The changes a lead can order. Each one edits the real files. They are applied in this order. */
public enum Fix {
    SPREAD(Team.FIRMWARE, "Spread the fleet over the interval", 2, 0) {
        @Override Optional<Change> apply(Files3 files, Facts f) {
            Design d = DesignReader.read(files).design();
            if (!d.onClock() && d.jitter()) return Optional.empty();
            String text = new Firmware(files.firmware()).with("REPORT_ON_CLOCK", 0);
            return change(files.withFirmware(new Firmware(text).with("RETRY_JITTER", 1)),
                    "Each device sends at its own offset, and retries wait a random time");
        }
    },
    BUFFER(Team.FIRMWARE, "Keep more readings on the device", 5, 0) {
        @Override Optional<Change> apply(Files3 files, Facts f) {
            Design d = DesignReader.read(files).design();
            int need = (int) Math.ceil(f.unreachableMin() * 60.0 / d.intervalS() * 1.25) + ceil(d.retryMaxS(), d.intervalS()) + 1;
            if (d.buffer() >= need) return Optional.empty();
            return change(files.withFirmware(new Firmware(files.firmware()).with("OFFLINE_BUFFER_READINGS", need)),
                    "Buffer " + d.buffer() + " to " + need + " readings, the outage plus a quarter");
        }
    },
    UPLOAD(Team.FIRMWARE, "Send a backlog in larger requests", 3, 0) {
        @Override Optional<Change> apply(Files3 files, Facts f) {
            Design d = DesignReader.read(files).design();
            if (d.uploadMax() >= 25) return Optional.empty();
            return change(files.withFirmware(new Firmware(files.firmware()).with("UPLOAD_MAX_READINGS", 25)),
                    "Up to 25 readings in one request instead of " + d.uploadMax());
        }
    },
    THROTTLE(Team.CLOUD, "Open the gateway to the account limit", 0.5, 0) {
        @Override Optional<Change> apply(Files3 files, Facts f) {
            Design d = DesignReader.read(files).design();
            if (d.throttleRate() >= RATE_QUOTA && d.throttleBurst() >= BURST_QUOTA) return Optional.empty();
            String text = files.terraform();
            text = TerraformEdit.set(text, tf -> tf.throttle.orElseThrow(), "throttling_rate_limit", Math.max(d.throttleRate(), RATE_QUOTA));
            text = TerraformEdit.set(text, tf -> tf.throttle.orElseThrow(), "throttling_burst_limit", Math.max(d.throttleBurst(), BURST_QUOTA));
            return change(files.withTerraform(text), "Rate " + Text.count(d.throttleRate()) + " to 10,000 a second, burst "
                    + Text.count(d.throttleBurst()) + " to 5,000: the default account quota");
        }
    },
    ONCE(Team.BACKEND, "Store a repeated reading once", 1, 0) {
        @Override Optional<Change> apply(Files3 files, Facts f) {
            StoreSql sql = new StoreSql(files.sql());
            if (sql.once() == StoreSql.Once.YES) return Optional.empty();
            return sql.withOnce().map(t -> new Change(files.withSql(t), "A unique key on what the device sends, and \"on conflict do nothing\""));
        }
    },
    BULK(Team.BACKEND, "Write a batch in one statement", 2, 0) {
        @Override Optional<Change> apply(Files3 files, Facts f) {
            StoreSql sql = new StoreSql(files.sql());
            if (sql.bulk()) return Optional.empty();
            return sql.withBulk().map(t -> new Change(files.withSql(t), "One insert from arrays instead of one insert per reading"));
        }
    },
    BATCH(Team.CLOUD, "Give each worker a larger batch", 1, 0) {
        @Override Optional<Change> apply(Files3 files, Facts f) {
            Design d = DesignReader.read(files).design();
            if (d.batchSize() >= 100) return Optional.empty();
            String text = TerraformEdit.set(files.terraform(), tf -> tf.mapping, "batch_size", 100);
            if (d.windowS() == 0) text = TerraformEdit.set(text, tf -> tf.mapping, "maximum_batching_window_in_seconds", 1);
            return change(files.withTerraform(text), "Batch size " + d.batchSize() + " to 100, with the 1 s window AWS then asks for");
        }
    },
    DB_SIZE(Team.CLOUD, "Move the database one size up", 1, 47) {
        @Override Optional<Change> apply(Files3 files, Facts f) {
            Design d = DesignReader.read(files).design();
            return DbClass.of(d.dbClass()).flatMap(DbClass::nextSize).map(up -> new Change(
                    files.withTerraform(TerraformEdit.setText(files.terraform(), tf -> tf.database, "instance_class", up.name())),
                    d.dbClass() + " to " + up.name()));
        }
    },
    HOLD(Team.CLOUD, "Hold messages through a database outage", 0.5, 0) {
        @Override Optional<Change> apply(Files3 files, Facts f) {
            Design d = DesignReader.read(files).design();
            int visibility = Math.max(d.visibilityS(), 6 * d.functionTimeoutS());
            int receives = d.maxReceives() == Design.NONE ? Design.NONE
                    : Math.min(1000, Math.max(d.maxReceives(), 1 + ceil(f.databaseDownMin() * 75, visibility)));
            if (visibility == d.visibilityS() && receives == d.maxReceives()) return Optional.empty();
            String text = files.terraform();
            if (visibility != d.visibilityS()) text = TerraformEdit.set(text, tf -> tf.queue, "visibility_timeout_seconds", visibility);
            if (receives != d.maxReceives()) text = TerraformEdit.maxReceiveCount(text, receives);
            return change(files.withTerraform(text), (receives == Design.NONE ? "" : receives + " attempts, ") + visibility + " s apart");
        }
    },
    PROXY(Team.CLOUD, "Put a connection proxy before the database", 3, 22) {
        @Override Optional<Change> apply(Files3 files, Facts f) {
            if (DesignReader.read(files).design().proxy()) return Optional.empty();
            return change(files.withTerraform(TerraformEdit.addProxy(files.terraform())), "Workers wait for a connection instead of being refused");
        }
    },
    CAP(Team.CLOUD, "Cap the workers the queue may start", 0.5, 0) {
        @Override Optional<Change> apply(Files3 files, Facts f) {
            Design d = DesignReader.read(files).design();
            double byConnections = 0.8 * d.freeConnections(f);
            // Each writer gets its share of the row rate, and a batch must finish in half the function timeout.
            double byTimeout = d.rowsPerSecond(f) * d.functionTimeoutS() / 2 / ((double) d.batchSize() * d.uploadMax());
            int cap = (int) Math.min(d.workerCap(), Math.min(byConnections, byTimeout));
            if (cap < 2 || d.maxConcurrency() != Design.NONE && d.maxConcurrency() <= cap) return Optional.empty();
            return change(files.withTerraform(TerraformEdit.cap(files.terraform(), cap)),
                    "At most " + cap + " workers: " + (byConnections <= byTimeout ? "80 % of the free connections" : "what the database can write in half the function timeout"));
        }
    };

    public enum Team { FIRMWARE, CLOUD, BACKEND }

    public record Change(Files3 files, String summary) {}

    private static final int RATE_QUOTA = 10_000;
    private static final int BURST_QUOTA = 5_000;

    public final Team team;
    public final String title;
    public final double days;
    public final double monthly;

    Fix(Team team, String title, double days, double monthly) {
        this.team = team;
        this.title = title;
        this.days = days;
        this.monthly = monthly;
    }

    /** The changed files, or empty when there is nothing to change or the files do not allow it. */
    abstract Optional<Change> apply(Files3 files, Facts f);

    private static Optional<Change> change(Files3 files, String summary) { return Optional.of(new Change(files, summary)); }

    private static int ceil(int a, int b) { return (a + b - 1) / b; }
}
