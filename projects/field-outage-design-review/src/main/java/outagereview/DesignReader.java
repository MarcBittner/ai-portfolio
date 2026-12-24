package outagereview;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

/** Turns the three files into a {@link Design}. A silent file means the AWS default, and the default is listed. */
public final class DesignReader {
    private final Map<String, Integer> lines = new HashMap<>();
    private final List<String> defaults = new ArrayList<>();
    private Terraform tf;

    private DesignReader() {}

    public static Design.Read read(Files3 files) { return new DesignReader().design(files); }

    private Design.Read design(Files3 files) {
        Firmware fw = new Firmware(files.firmware());
        StoreSql sql = new StoreSql(files.sql());
        lines.put("sql.insert", sql.insertLine());
        tf = new Terraform(files.terraform());

        String dbClass = tf.database.attrs().containsKey("instance_class")
                ? tf.hcl.string(tf.database.attrs().get("instance_class")) : "";
        int dbLine = tf.database.attrs().containsKey("instance_class")
                ? tf.database.attrs().get("instance_class").start() : tf.database.start();
        DbClass size = DbClass.of(dbClass).orElseThrow(() -> tf.hcl.unreadable(dbLine,
                "instance_class \"" + dbClass + "\" is not in this review's table (t3, t4g, m5 to m8, r5 to r8, up to 4xlarge)."));
        lines.put("db", tf.hcl.line(dbLine));
        int connections = tf.maxConnections.map(a -> {
            lines.put("connections", tf.hcl.line(a.start()));
            return tf.hcl.integer(a);
        }).orElseGet(() -> {
            defaults.add("max_connections = " + size.defaultMaxConnections() + ", from the RDS formula for " + dbClass);
            return size.defaultMaxConnections();
        });

        int maxReceives = Design.NONE;
        if (tf.redrive.isPresent()) {
            Hcl.Attr count = tf.hcl.maxReceiveCount(tf.redrive.get())
                    .orElseThrow(() -> tf.hcl.unreadable(tf.redrive.get().start(), "redrive_policy has no maxReceiveCount."));
            maxReceives = tf.hcl.integer(count);
            within(count, maxReceives, 1, 1000);
            lines.put("maxReceives", tf.hcl.line(count.start()));
        } else {
            defaults.add("no dead-letter queue");
        }
        if (tf.mapping.child("scaling_config").isPresent()) {
            Hcl.Block scaling = tf.mapping.child("scaling_config").get();
            lines.put("cap", tf.hcl.line(scaling.start()));
        }
        lines.put("mapping", tf.hcl.line(tf.mapping.start()));
        lines.put("function", tf.hcl.line(tf.function.start()));
        lines.put("queue", tf.hcl.line(tf.queue.start()));

        int retryBase = firmware(fw, "RETRY_BASE_S", 1, 3600);
        Design d = new Design(
                firmware(fw, "REPORT_INTERVAL_S", 5, 900),
                firmware(fw, "REPORT_ON_CLOCK", 0, 1) == 1,
                firmware(fw, "UPLOAD_MAX_READINGS", 1, 500),
                firmware(fw, "OFFLINE_BUFFER_READINGS", 1, 1_000_000),
                retryBase,
                firmware(fw, "RETRY_MAX_S", retryBase, 3600),
                firmware(fw, "RETRY_JITTER", 0, 1) == 1,
                throttle("throttling_rate_limit", 10_000),
                throttle("throttling_burst_limit", 5_000),
                number(tf.queue, "visibility_timeout_seconds", 30, 0, 43_200, "queue"),
                number(tf.queue, "message_retention_seconds", 345_600, 60, 1_209_600, "queue"),
                maxReceives,
                tf.dlq.map(q -> number(q, "message_retention_seconds", 345_600, 60, 1_209_600, "dead-letter queue")).orElse(Design.NONE),
                number(tf.function, "timeout", 3, 1, 900, "function"),
                reserved(),
                number(tf.mapping, "batch_size", 10, 1, 10_000, "event source mapping"),
                number(tf.mapping, "maximum_batching_window_in_seconds", 0, 0, 300, "event source mapping"),
                tf.mapping.child("scaling_config").map(b -> number(b, "maximum_concurrency", Design.NONE, 2, 1000, "scaling")).orElse(Design.NONE),
                tf.mapping.attrs().containsKey("function_response_types")
                        && tf.hcl.resolved(tf.mapping.attrs().get("function_response_types")).contains("\"ReportBatchItemFailures\""),
                dbClass, connections, tf.proxy(), sql.once(), sql.bulk());
        if (d.reservedConcurrency() == Design.NONE && d.maxConcurrency() == Design.NONE) {
            defaults.add("no limit on workers, so the account quota of " + Text.count(Design.ACCOUNT_CONCURRENCY) + " applies");
        }
        if (!tf.mapping.attrs().containsKey("maximum_batching_window_in_seconds")) defaults.add("maximum_batching_window_in_seconds = 0 on the event source mapping");
        return new Design.Read(d, Map.copyOf(lines), List.copyOf(defaults));
    }

    private int firmware(Firmware fw, String name, int min, int max) {
        int v = fw.value(name, min, max);
        lines.put("fw." + name, fw.line(name));
        return v;
    }

    private int throttle(String name, int accountDefault) {
        return tf.throttle.map(b -> number(b, name, accountDefault, 1, 1_000_000, "gateway stage")).orElseGet(() -> {
            defaults.add(name + " = " + accountDefault + ", the account default");
            return accountDefault;
        });
    }

    private int reserved() {
        Hcl.Attr a = tf.function.attrs().get("reserved_concurrent_executions");
        if (a == null || a.expr().equals("-1")) return Design.NONE;
        return number(tf.function, "reserved_concurrent_executions", Design.NONE, 1, 10_000, "function");
    }

    private int number(Hcl.Block block, String name, int awsDefault, int min, int max, String on) {
        Hcl.Attr a = block.attrs().get(name);
        if (a == null) {
            if (awsDefault != Design.NONE) defaults.add(name + " = " + awsDefault + " on the " + on);
            return awsDefault;
        }
        int v = tf.hcl.integer(a);
        within(a, v, min, max);
        lines.put(on.equals("dead-letter queue") ? "dlq." + name : name, tf.hcl.line(a.start()));
        return v;
    }

    private void within(Hcl.Attr a, int v, int min, int max) {
        if (v < min || v > max) {
            throw tf.hcl.unreadable(a.start(), a.name() + " is " + v + ". Allowed here: " + min + " to " + max + ".");
        }
    }
}
