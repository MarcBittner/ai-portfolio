package mergecheck;

import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.DriverManager;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.concurrent.atomic.AtomicLong;

/** One throwaway database and one topic log, new for each trial. */
final class World implements AutoCloseable {
    static final String OUTBOX = "outbox";
    static final int MAX_ROWS = 200;
    private static final AtomicLong NUMBER = new AtomicLong();

    record Message(String topic, String key, String payload) {
        @Override
        public String toString() {
            return topic + (key == null ? "" : " [" + key + "]") + " " + payload;
        }
    }

    record Table(List<String> key, List<Map<String, String>> rows) {
    }

    /** What the rest of the company would see at the end. */
    record State(Map<String, Table> tables, List<Message> sent) {
    }

    private final String url = "jdbc:h2:mem:bench" + NUMBER.incrementAndGet() + ";LOCK_TIMEOUT=10000;QUERY_TIMEOUT=4000";
    private final Connection owner;
    private final Map<String, List<String>> keys = new TreeMap<>();
    private final Map<String, List<String>> columns = new TreeMap<>();
    final List<Message> sent = new ArrayList<>();

    World(List<String> schema) {
        try {
            owner = DriverManager.getConnection(url, "owner", "");
            try (Statement s = owner.createStatement()) {
                for (String sql : schema) if (!s.execute(sql) && s.getUpdateCount() > MAX_ROWS) throw new Unsupported("Tables: one INSERT writes more than 200 rows.");
                // The handler gets no rights beyond rows, in case the word check lets something through.
                s.execute("CREATE USER handler PASSWORD ''");
                s.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON SCHEMA PUBLIC TO handler");
            }
            shape();
        } catch (SQLException e) {
            throw new Unsupported("Tables: " + words(e) + ".");
        }
    }

    static String words(SQLException e) {
        String m = e.getMessage() == null ? "the database refused this" : e.getMessage().lines().findFirst().orElse("");
        int cut = m.indexOf("; SQL statement:");
        m = cut > 0 ? m.substring(0, cut) : m;
        return m.length() > 220 ? m.substring(0, 220) : m;
    }

    private void shape() throws SQLException {
        DatabaseMetaData meta = owner.getMetaData();
        try (ResultSet r = meta.getColumns(null, "PUBLIC", null, null)) {
            while (r.next()) {
                // Numbers the database hands out and clock times differ between two correct runs.
                boolean own = "YES".equals(r.getString("IS_AUTOINCREMENT")) || r.getString("TYPE_NAME").startsWith("TIME") || r.getString("TYPE_NAME").equals("DATE");
                List<String> c = columns.computeIfAbsent(r.getString("TABLE_NAME"), t -> new ArrayList<>());
                if (!own) c.add(r.getString("COLUMN_NAME"));
            }
        }
        if (columns.isEmpty()) throw new Unsupported("Tables: there is no CREATE TABLE.");
        for (String t : columns.keySet()) {
            var key = new ArrayList<String>();
            try (ResultSet r = meta.getPrimaryKeys(null, "PUBLIC", t)) {
                while (r.next()) if (columns.get(t).contains(r.getString("COLUMN_NAME"))) key.add(r.getString("COLUMN_NAME").toLowerCase(Locale.ROOT));
            }
            keys.put(t, key);
        }
    }

    Connection connect() throws SQLException {
        return DriverManager.getConnection(url, "handler", "");
    }

    State state() {
        var tables = new LinkedHashMap<String, Table>();
        var out = new ArrayList<>(sent);
        try (Statement s = owner.createStatement()) {
            for (var e : columns.entrySet()) {
                String name = e.getKey().toLowerCase(Locale.ROOT);
                List<String> cols = e.getValue();
                var rows = new ArrayList<Map<String, String>>();
                if (!cols.isEmpty()) try (ResultSet r = s.executeQuery("SELECT " + String.join(", ", cols) + " FROM " + e.getKey() + (name.equals(OUTBOX) ? "" : " ORDER BY " + String.join(", ", cols)))) {
                    while (r.next()) {
                        if (rows.size() >= MAX_ROWS) throw new Unsupported("Table " + name + " has more than 200 rows.");
                        var row = new LinkedHashMap<String, String>();
                        for (String c : cols) row.put(c.toLowerCase(Locale.ROOT), r.getString(c));
                        rows.add(row);
                    }
                }
                if (name.equals(OUTBOX)) for (var row : rows) out.add(relay(row));
                else tables.put(name, new Table(keys.get(e.getKey()), rows));
            }
        } catch (SQLException e) {
            throw new Unsupported("Tables: " + words(e) + ".");
        }
        return new State(tables, out);
    }

    /** The bench plays the relay that sends the rows of an outbox table. */
    private static Message relay(Map<String, String> row) {
        if (!row.keySet().containsAll(Set.of("topic", "msg_key", "payload"))) throw new Unsupported("Tables: outbox needs the columns topic, msg_key and payload.");
        return new Message(row.get("topic"), row.get("msg_key"), row.get("payload"));
    }

    static Set<Message> distinct(State s) {
        return new LinkedHashSet<>(s.sent);
    }

    @Override
    public void close() {
        try (owner; Statement s = owner.createStatement()) {
            s.execute("SHUTDOWN IMMEDIATELY");
        } catch (SQLException e) {
            // The database is in memory only, and goes with its last connection.
        }
    }
}
