package demo.cc;

import java.time.Instant;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;

@Service
public class Desk implements ApplicationRunner {
    static final String REPORT = """
        SELECT outcome, count(*) AS calls, round(avg(talk_seconds)) AS avg_talk_seconds
        FROM call_history
        WHERE queue = 'billing' AND started_at > now() - interval '24 hours'
        GROUP BY outcome ORDER BY outcome""";

    private final JdbcTemplate db;
    private Map<String, String> expected = Map.of();
    private boolean ordered;

    public Desk(JdbcTemplate db) {
        this.db = db;
    }

    /** The first screen shows the faulty integration, so the problem is visible before any click. */
    @Override
    public void run(ApplicationArguments args) {
        db.execute("VACUUM ANALYZE call_history");
        replay(false);
    }

    public String apply(CallEvent e, boolean inOrder) {
        if (db.queryForObject("SELECT count(*) FROM agents WHERE extension = ?", Integer.class, e.extension()) == 0) {
            throw new IllegalArgumentException("unknown agent extension: " + e.extension());
        }
        return db.queryForObject("SELECT apply_call_event(?,?,?,?,?,?,?,?,?)", String.class,
            e.platform(), e.eventId(), e.callRef(), e.extension(), e.phone(), e.state(), e.eventMs(), e.body(), inOrder);
    }

    public synchronized Map<String, Object> replay(boolean inOrder) {
        db.execute("TRUNCATE calls, platform_events RESTART IDENTITY");
        var traffic = Shift.build(7, Instant.now().minusSeconds(900));
        for (var m : traffic.messages()) {
            apply(m.platform().equals("genesys") ? Adapters.genesys(m.body()) : Adapters.cisco(m.body()), inOrder);
        }
        expected = traffic.expected();
        ordered = inOrder;
        return board();
    }

    public synchronized Map<String, Object> board() {
        var agents = new ArrayList<Map<String, Object>>();
        int wrong = 0;
        for (var agent : db.queryForList("SELECT * FROM agents ORDER BY extension")) {
            String ext = (String) agent.get("extension");
            var open = openCall(ext);
            var shows = open == null ? null : (String) open.get("call_ref");
            boolean matches = Objects.equals(shows, expected.get(ext));
            if (!matches) wrong++;
            var row = new LinkedHashMap<>(agent);
            row.put("shows", shows);
            row.put("state", open == null ? "free" : open.get("state"));
            row.put("platformSays", expected.get(ext));
            row.put("matches", matches);
            agents.add(row);
        }
        var outcomes = new LinkedHashMap<String, Object>(Map.of("applied", 0, "duplicate", 0, "late", 0));
        db.query("SELECT outcome, count(*) FROM platform_events GROUP BY outcome",
            rs -> { outcomes.put(rs.getString(1), rs.getLong(2)); });
        var result = new LinkedHashMap<String, Object>();
        result.put("ordered", ordered);
        result.put("wrongDesktops", wrong);
        result.put("messages", outcomes);
        result.put("agents", agents);
        return result;
    }

    private Map<String, Object> openCall(String extension) {
        var rows = db.queryForList("""
            SELECT call_ref, state, phone FROM calls
            WHERE extension = ? AND state <> 'ended' ORDER BY received DESC LIMIT 1""", extension);
        return rows.isEmpty() ? null : rows.get(0);
    }

    public synchronized Map<String, Object> screenPop(String extension) {
        long started = System.nanoTime();
        var rows = db.queryForList("""
            SELECT c.call_ref, c.state, c.phone, u.name, u.plan, u.open_case
            FROM calls c LEFT JOIN customers u ON u.phone = c.phone
            WHERE c.extension = ? AND c.state <> 'ended' ORDER BY c.received DESC LIMIT 1""", extension);
        var result = new LinkedHashMap<String, Object>();
        result.put("extension", extension);
        result.put("lookupMs", Math.round((System.nanoTime() - started) / 10_000.0) / 100.0);
        result.put("call", rows.isEmpty() ? null : rows.get(0));
        result.put("stale", rows.isEmpty() ? expected.get(extension) != null
            : !rows.get(0).get("call_ref").equals(expected.get(extension)));
        return result;
    }

    public List<Map<String, Object>> recentMessages() {
        return db.queryForList("""
            SELECT id, platform, call_ref, state, outcome, body FROM platform_events
            WHERE outcome <> 'applied' OR id > (SELECT max(id) - 6 FROM platform_events)
            ORDER BY id DESC LIMIT 14""");
    }

    public synchronized Map<String, Object> report(Boolean index) {
        if (Boolean.TRUE.equals(index)) {
            db.execute("""
                CREATE INDEX IF NOT EXISTS call_history_queue_time
                ON call_history (queue, started_at) INCLUDE (outcome, talk_seconds)""");
            db.execute("VACUUM ANALYZE call_history");
        } else if (Boolean.FALSE.equals(index)) {
            db.execute("DROP INDEX IF EXISTS call_history_queue_time");
        }
        var plan = db.queryForList("EXPLAIN (ANALYZE, BUFFERS) " + REPORT, String.class);
        var result = new LinkedHashMap<String, Object>();
        result.put("indexed", db.queryForObject("SELECT to_regclass('call_history_queue_time') IS NOT NULL", Boolean.class));
        result.put("historyRows", db.queryForObject("SELECT count(*) FROM call_history", Long.class));
        result.put("executionMs", plan.stream().filter(l -> l.startsWith("Execution Time:"))
            .map(l -> Double.parseDouble(l.replaceAll("[^0-9.]", ""))).findFirst().orElse(null));
        result.put("rows", db.queryForList(REPORT));
        result.put("sql", REPORT);
        result.put("plan", String.join("\n", plan));
        return result;
    }
}
