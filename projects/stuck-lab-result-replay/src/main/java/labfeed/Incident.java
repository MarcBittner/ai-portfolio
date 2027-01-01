package labfeed;

import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.Instant;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Deque;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import labfeed.Diagnosis.Cause;

/**
 * One visitor's pipeline: its own topic, consumer group, consumer process and database rows.
 * A single thread sends the made-up results, samples the broker and moves the phases on.
 */
final class Incident implements Runnable {
    enum Fault { BAD_RECORD, CONSUMER_DIES, SLOW_DATABASE }

    enum Phase { STARTING, LIVE, REPAIRING, PROVEN, FAILED }

    private static final int SAMPLES = 60;
    private static final int MOST_MESSAGES = 3000;

    final String session;
    private final Fault fault;
    private final String bootstrap;
    private final String database;
    private final Feed feed;
    private final LabFeed lab;
    private final Thread thread;

    private Connection connection;
    private Store store;
    private volatile ConsumerProcess consumer;
    private Connection report;

    private volatile Phase phase = Phase.STARTING;
    private volatile boolean closed;
    private volatile long lastSeen = System.nanoTime();
    private final long born = System.nanoTime();

    private final Deque<long[]> history = new ArrayDeque<>();
    private final long[] committed = new long[Feed.PARTITIONS];
    private final long[] lag = new long[Feed.PARTITIONS];
    private final Instant[] movedAt = new Instant[Feed.PARTITIONS];
    private int members = 1;
    private boolean joined;
    private Blocker blocker;
    private Instant blockerSeen = Instant.EPOCH;
    private Cause repaired;
    private Integer exitCode;
    private Map<String, Object> proof;
    private String recordAt;
    private String recordBody;
    private final List<Map<String, Object>> supervisor = new ArrayList<>();
    private final List<Map<String, Object>> earlierLines = new ArrayList<>();

    record Blocker(int pid, String application, String state, long seconds) {}

    Incident(String session, Fault fault, String bootstrap, String database) {
        this.session = session;
        this.fault = fault;
        this.bootstrap = bootstrap;
        this.database = database;
        this.feed = new Feed(bootstrap, "lab-results-" + session);
        this.lab = new LabFeed(feed);
        this.thread = new Thread(this, "incident-" + session);
        thread.setDaemon(true);
    }

    Fault fault() {
        return fault;
    }

    boolean failed() {
        return phase == Phase.FAILED;
    }

    void start() {
        thread.start();
    }

    void touch() {
        lastSeen = System.nanoTime();
    }

    long idleSeconds() {
        return (System.nanoTime() - lastSeen) / 1_000_000_000L;
    }

    long ageSeconds() {
        return (System.nanoTime() - born) / 1_000_000_000L;
    }

    /** Stops the consumer at once; the thread then removes the topic and the rows. */
    void close() {
        closed = true;
        ConsumerProcess running = consumer;
        if (running != null) {
            running.kill();
        }
    }

    void awaitClosed() {
        close();
        try {
            thread.join(15000);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
    }

    @Override
    public void run() {
        try {
            setUp();
            int tick = 0;
            while (!closed) {
                Thread.sleep(500);
                synchronized (this) {
                    // Two results a second on each partition, while the incident is open.
                    if (phase == Phase.LIVE && lab.sent() < MOST_MESSAGES) {
                        lab.results(1);
                    }
                    if (++tick % 2 == 0) {
                        step(tick / 2);
                    }
                }
            }
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        } catch (Exception e) {
            phase = Phase.FAILED;
            System.out.println(Json.write(Json.line("supervisor", "ERROR", "incident_failed", "error", String.valueOf(e))));
            e.printStackTrace();
            while (!closed) {
                try {
                    Thread.sleep(250);
                } catch (InterruptedException stop) {
                    break;
                }
            }
        } finally {
            tearDown();
        }
    }

    private void setUp() throws Exception {
        connection = Store.connect(database, "api-" + session);
        store = new Store(connection, session);
        feed.create();
        startConsumer();
        lab.members();
        lab.results(4);
        if (fault == Fault.BAD_RECORD) {
            lab.malformedResult();
        }
        lab.results(4);
        Instant now = Instant.now();
        for (int p = 0; p < Feed.PARTITIONS; p++) {
            movedAt[p] = now;
        }
        phase = Phase.LIVE;
    }

    private void startConsumer() throws Exception {
        if (consumer != null) {
            earlierLines.addAll(consumer.lines());
        }
        consumer = ConsumerProcess.start(bootstrap, feed.topic(), session, database, line -> {
            if (!"record_stored".equals(line.get("event")) && !"offsets_committed".equals(line.get("event"))) {
                System.out.println(Json.write(line));
            }
        });
    }

    private void step(int second) throws Exception {
        if (phase == Phase.LIVE) {
            inject(second);
        }
        if (phase == Phase.PROVEN) {
            return;
        }
        sample();
        if (phase == Phase.REPAIRING && caughtUp()) {
            prove();
        }
    }

    private void inject(int second) throws Exception {
        if (fault == Fault.CONSUMER_DIES && exitCode == null && second >= 3) {
            if (second == 3) {
                consumer.command("DIE_AFTER 20");
                lab.results(12);
            } else if (consumer.saw("stored_offset_not_committed")) {
                exitCode = consumer.kill();
                supervisor.add(Json.line("supervisor", "ERROR", "consumer_exited", "exitCode", exitCode, "signal", "SIGKILL"));
                System.out.println(Json.write(supervisor.getLast()));
            }
        }
        if (fault == Fault.SLOW_DATABASE && report == null && second >= 3) {
            report = Store.connect(database, "care-report-" + session);
            report.setAutoCommit(false);
            try (PreparedStatement s = report.prepareStatement("SELECT * FROM pipeline WHERE session = ? FOR UPDATE")) {
                s.setString(1, session);
                s.executeQuery().close();
            }
        }
    }

    private void sample() throws SQLException {
        Map<Integer, Long> ends = feed.ends();
        Map<Integer, Long> positions = feed.committed(session);
        members = feed.members(session);
        joined |= members > 0;
        Instant now = Instant.now();
        long[] sample = new long[Feed.PARTITIONS + 1];
        sample[0] = now.toEpochMilli();
        for (int p = 0; p < Feed.PARTITIONS; p++) {
            long position = positions.get(p);
            long waiting = Math.max(0, ends.get(p) - position);
            if (!joined || position != committed[p] || waiting == 0 || lag[p] == 0) {
                movedAt[p] = now;
            }
            committed[p] = position;
            lag[p] = waiting;
            sample[p + 1] = waiting;
        }
        // The graph starts once the consumer has reached every partition, not with its start-up backlog.
        if (!history.isEmpty() || committed[0] > 0 && committed[1] > 0 && committed[2] > 0) {
            history.add(sample);
        }
        if (history.size() > SAMPLES) {
            history.removeFirst();
        }
        findBlocker();
    }

    /** Who holds the lock our consumer is waiting for, straight from PostgreSQL. */
    private void findBlocker() throws SQLException {
        try (PreparedStatement s = connection.prepareStatement("""
                SELECT b.pid, b.application_name, b.state, extract(epoch FROM now() - b.xact_start)::bigint
                FROM pg_stat_activity a CROSS JOIN LATERAL unnest(pg_blocking_pids(a.pid)) AS x(pid)
                JOIN pg_stat_activity b ON b.pid = x.pid
                WHERE a.application_name = ?""")) {
            s.setString(1, "lab-consumer-" + session);
            try (ResultSet r = s.executeQuery()) {
                if (r.next()) {
                    blocker = new Blocker(r.getInt(1), r.getString(2).replace("-" + session, ""), r.getString(3), r.getLong(4));
                    blockerSeen = Instant.now();
                }
            }
        }
        connection.commit();
    }

    private Map<String, Object> lastFailure() {
        List<Map<String, Object>> failed = LogSearch.run("event=record_failed", consumer.lines());
        return failed.isEmpty() ? null : failed.getLast();
    }

    private Cause cause() {
        List<Diagnosis.Partition> partitions = new ArrayList<>();
        Instant now = Instant.now();
        for (int p = 0; p < Feed.PARTITIONS; p++) {
            long still = movedAt[p] == null ? 0 : now.getEpochSecond() - movedAt[p].getEpochSecond();
            partitions.add(new Diagnosis.Partition(p, lag[p], committed[p], still));
        }
        Map<String, Object> failed = lastFailure();
        // A consumer still starting is in no group yet; that is not a stop.
        int listed = !joined && consumer.alive() ? 1 : members;
        return Diagnosis.of(new Diagnosis.Evidence(partitions, listed,
                failed == null ? null : ((Number) failed.get("offset")).longValue(),
                failed == null ? null : ((Number) failed.get("partition")).intValue(),
                blocker != null && blockerSeen.isAfter(now.minusSeconds(8))
                        && !LogSearch.run("event=db_write_failed", consumer.lines()).isEmpty()));
    }

    private static boolean repairable(Cause cause) {
        return cause == Cause.BAD_RECORD || cause == Cause.CONSUMER_DOWN || cause == Cause.DATABASE_BLOCKED;
    }

    synchronized void repair() {
        touch();
        if (phase != Phase.LIVE) {
            return;
        }
        Cause cause = cause();
        if (!repairable(cause)) {
            return;
        }
        try {
            switch (cause) {
                case BAD_RECORD -> {
                    Map<String, Object> failed = lastFailure();
                    consumer.command("SET_ASIDE " + failed.get("partition") + " " + failed.get("offset"));
                }
                case CONSUMER_DOWN -> startConsumer();
                default -> {
                    try (PreparedStatement s = connection.prepareStatement("SELECT pg_terminate_backend(?)")) {
                        s.setInt(1, blocker.pid());
                        s.executeQuery().close();
                    }
                    connection.commit();
                    supervisor.add(Json.line("supervisor", "WARN", "blocking_session_ended", "application", blocker.application()));
                }
            }
        } catch (Exception e) {
            throw new IllegalStateException("the repair could not run", e);
        }
        repaired = cause;
        phase = Phase.REPAIRING;
    }

    private boolean caughtUp() {
        return members > 0 && lag[0] + lag[1] + lag[2] == 0;
    }

    /** Reads the whole topic again and holds it against the database, message id by message id. */
    private void prove() throws SQLException {
        List<String> topic = feed.audit();
        Set<String> sent = new HashSet<>(topic);
        Set<String> accounted = new HashSet<>(store.messageIds());
        Store.Counts c = store.counts();
        long missing = sent.stream().filter(id -> !accounted.contains(id)).count();
        Map<String, Object> p = new LinkedHashMap<>();
        p.put("sent", sent.size());
        p.put("stored", c.stored());
        p.put("setAside", c.setAside());
        p.put("held", c.held());
        p.put("redelivered", c.redelivered());
        p.put("doubles", c.doubles());
        p.put("missing", missing);
        p.put("balanced", missing == 0 && c.doubles() == 0 && sent.size() == c.stored() + c.setAside());
        proof = p;
        phase = Phase.PROVEN;
        earlierLines.addAll(consumer.lines());
        consumer.kill();
    }

    private List<Map<String, Object>> allLines() {
        List<Map<String, Object>> lines = new ArrayList<>(earlierLines);
        if (phase != Phase.PROVEN && consumer != null) {
            lines.addAll(consumer.lines());
        }
        lines.addAll(supervisor);
        return lines;
    }

    synchronized Map<String, Object> view() {
        touch();
        Cause cause = phase == Phase.LIVE ? cause() : repaired == null ? Cause.HEALTHY : repaired;
        Map<String, Object> v = new LinkedHashMap<>();
        v.put("phase", phase.name());
        v.put("cause", cause.name());
        v.put("canRepair", phase == Phase.LIVE && repairable(cause));
        List<Integer> stuck = new ArrayList<>();
        Instant since = null;
        long waiting = 0;
        List<Map<String, Object>> partitions = new ArrayList<>();
        for (int p = 0; p < Feed.PARTITIONS; p++) {
            boolean isStuck = phase == Phase.LIVE && repairable(cause) && lag[p] > 0
                    && (cause == Cause.CONSUMER_DOWN || Instant.now().getEpochSecond() - movedAt[p].getEpochSecond() >= Diagnosis.STILL_SECONDS);
            if (isStuck) {
                stuck.add(p);
                waiting += lag[p];
                since = since == null || movedAt[p].isBefore(since) ? movedAt[p] : since;
            }
            partitions.add(Map.of("partition", p, "lag", lag[p], "committed", committed[p], "stuck", isStuck));
        }
        v.put("since", since == null ? null : since.toString());
        v.put("waiting", waiting);
        v.put("stuckPartitions", stuck);
        v.put("partitions", partitions);
        v.put("history", history.stream().map(s -> Map.of("time", Instant.ofEpochMilli(s[0]).toString(),
                "lag", List.of(s[1], s[2], s[3]))).toList());
        if (store == null) {
            return v;
        }
        try {
            describe(v, cause);
        } catch (SQLException e) {
            throw new IllegalStateException(e);
        }
        return v;
    }

    private void describe(Map<String, Object> v, Cause cause) throws SQLException {
        List<Map<String, Object>> lines = allLines();
        String query = switch (cause) {
            case BAD_RECORD -> "service=lab-consumer event=record_failed";
            case CONSUMER_DOWN -> "service=supervisor event=consumer_exited";
            case DATABASE_BLOCKED -> "service=lab-consumer event=db_write_failed";
            default -> null;
        };
        if (query != null) {
            List<Map<String, Object>> found = LogSearch.run(query, lines);
            Map<String, Object> evidence = new LinkedHashMap<>();
            evidence.put("query", query);
            evidence.put("matches", found.size());
            evidence.put("lines", found.stream().skip(Math.max(0, found.size() - 2)).map(Json::write).toList());
            if (!found.isEmpty() && found.getLast().get("correlationId") != null) {
                Object id = found.getLast().get("correlationId");
                evidence.put("follow", "correlationId=" + id);
                evidence.put("followMatches", LogSearch.run("correlationId=" + id, lines).size());
            }
            v.put("evidence", evidence);
        }
        if (cause == Cause.BAD_RECORD) {
            List<Map<String, Object>> failed = LogSearch.run("event=record_failed", lines);
            if (!failed.isEmpty()) {
                Map<String, Object> f = failed.getLast();
                Map<String, Object> record = new LinkedHashMap<>();
                for (String key : List.of("correlationId", "partition", "offset", "field", "expected", "found")) {
                    record.put(key, f.get(key));
                }
                String at = f.get("partition") + ":" + f.get("offset");
                if (!at.equals(recordAt)) {
                    recordBody = feed.read(((Number) f.get("partition")).intValue(), ((Number) f.get("offset")).longValue());
                    recordAt = at;
                }
                record.put("body", recordBody);
                v.put("record", record);
            }
        }
        if (cause == Cause.DATABASE_BLOCKED && blocker != null) {
            v.put("blocker", Map.of("application", blocker.application(), "state", blocker.state(), "seconds", blocker.seconds()));
        }
        if (cause == Cause.CONSUMER_DOWN) {
            v.put("exitCode", exitCode);
        }
        v.put("aside", store.setAsideList(4).stream().map(a -> Map.of("messageId", a.messageId(), "member", a.patient(),
                "partition", a.partition(), "offset", a.offset(), "reason", a.reason())).toList());
        v.put("proof", proof);
        if (proof != null) {
            v.put("runbook", Runbook.of(repaired, query, v, proof));
        }
    }

    private void tearDown() {
        try {
            if (consumer != null) {
                consumer.kill();
            }
            if (report != null) {
                report.close();
            }
            feed.delete(session);
            if (store != null) {
                store.forget();
                store.close();
            }
        } catch (Exception e) {
            System.out.println(Json.write(Json.line("supervisor", "WARN", "cleanup_failed", "error", String.valueOf(e))));
        }
    }
}
