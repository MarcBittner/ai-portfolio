package bench;

import java.net.URI;
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.ResultSetMetaData;
import java.sql.SQLException;
import java.sql.Statement;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.UUID;
import java.util.regex.Pattern;
import java.util.stream.Collectors;

/** One schema in PostgreSQL for one check, dropped at its end. The visitor's SQL runs as a role without rights outside of it. */
class Db implements AutoCloseable {
    private static final Pattern COMMENT = Pattern.compile("--[^\\n]*|/\\*.*?\\*/", Pattern.DOTALL);
    private static final Pattern REFUSED = Pattern.compile(
            "(?i)\\b(GENERATE_SERIES|REPEAT|LPAD|RPAD|RECURSIVE|INFORMATION_SCHEMA|CROSS|UNNEST|SET_CONFIG|CURRENT_SETTING|QUERY_TO_XML|"
                    + "TXID_\\w+|LO_\\w+|PG_\\w+|DBLINK\\w*|TABLESPACE|NOTIFY)\\b|[\"\\\\]");
    private static final int MAX_ROWS = 200;
    private static final String ROLE = "crash_bench_visitor";

    final Connection admin;
    final Connection[] consumer = new Connection[2];
    private final String schema = "c_" + UUID.randomUUID().toString().replace("-", "");
    private final List<String> seeds = new ArrayList<>();
    private String resetSql = "";
    final Map<String, List<String>> tables = new LinkedHashMap<>();
    final Map<String, String> keyColumn = new LinkedHashMap<>();
    private final Map<String, String> snapshotSql = new LinkedHashMap<>();

    Db(String tableSql) {
        try {
            admin = open(null);
            try (Statement s = admin.createStatement()) {
                s.execute("SELECT pg_advisory_lock(hashtext('" + schema + "'))");
                s.execute("CREATE SCHEMA " + schema + " AUTHORIZATION " + ROLE);
                s.execute("SET search_path = " + schema);
            }
            for (int i = 0; i < 2; i++) {
                consumer[i] = open(ROLE);
                try (Statement s = consumer[i].createStatement()) {
                    s.execute("SET search_path = " + schema);
                    s.execute("SET lock_timeout = 1");
                    s.execute("SET statement_timeout = 1000");
                    s.execute("SET client_min_messages = error");
                }
            }
            create(tableSql);
        } catch (SQLException e) {
            close();
            throw new BadInput("Tables: " + first(e.getMessage()));
        } catch (BadInput e) {
            close();
            throw e;
        }
    }

    /** Makes the role for the visitors. */
    static void prepare() throws SQLException {
        try (Connection c = open(null); Statement s = c.createStatement()) {
            s.execute("DO $$ BEGIN CREATE ROLE " + ROLE + " LOGIN PASSWORD 'visitor'; EXCEPTION WHEN duplicate_object OR unique_violation THEN NULL; END $$");
        }
    }

    /** Removes what a killed process left behind. A schema whose check still runs is locked and stays. */
    static void clean() throws SQLException {
        try (Connection c = open(null); Statement s = c.createStatement()) {
            s.execute("REVOKE CREATE ON SCHEMA public FROM PUBLIC");
            s.execute("DO $$ DECLARE n text; BEGIN FOR n IN SELECT nspname FROM pg_namespace WHERE nspname ~ '^c_[0-9a-f]{32}$' "
                    + "LOOP IF pg_try_advisory_lock(hashtext(n)) THEN EXECUTE 'DROP SCHEMA IF EXISTS ' || n || ' CASCADE'; END IF; END LOOP; END $$");
        }
    }

    static boolean answers() {
        try (Connection c = open(null)) {
            return c.isValid(2);
        } catch (SQLException e) {
            return false;
        }
    }

    private static Connection open(String role) throws SQLException {
        URI u = URI.create(System.getenv().getOrDefault("DATABASE_URL", "postgres://app@127.0.0.1:5433/postgres"));
        String[] login = u.getUserInfo().split(":", 2);
        String url = "jdbc:postgresql://" + u.getHost() + ":" + (u.getPort() < 0 ? 5432 : u.getPort()) + u.getPath();
        return DriverManager.getConnection(url, role == null ? login[0] : role, role != null ? "visitor" : login.length > 1 ? login[1] : "");
    }

    private void create(String tableSql) throws SQLException {
        for (String part : COMMENT.matcher(tableSql).replaceAll(" ").split(";")) {
            String sql = part.strip();
            if (sql.isEmpty()) {
                continue;
            }
            String word = sql.toUpperCase();
            if (!word.startsWith("CREATE TABLE") && !word.startsWith("INSERT INTO") && !word.startsWith("CREATE UNIQUE INDEX")) {
                throw new BadInput("Tables: only CREATE TABLE, CREATE UNIQUE INDEX and INSERT INTO are allowed here.");
            }
            refuseHeavy(sql, "Tables");
            try (Statement s = consumer[0].createStatement()) {
                if (word.startsWith("INSERT")) {
                    seeds.add(sql);
                } else {
                    s.execute(sql);
                }
            }
        }
        try (Statement s = admin.createStatement()) {
            try (ResultSet r = s.executeQuery("""
                    SELECT table_name, column_name, data_type, is_identity = 'YES' OR coalesce(column_default, '') LIKE 'nextval%%'
                    FROM information_schema.columns WHERE table_schema = '%s' ORDER BY table_name, ordinal_position""".formatted(schema))) {
                while (r.next()) {
                    List<String> columns = tables.computeIfAbsent(r.getString(1), k -> new ArrayList<>());
                    if (!r.getString(3).matches("(timestamp|time|date).*") && !r.getBoolean(4)) {
                        columns.add(r.getString(2));
                    }
                }
            }
            try (ResultSet r = s.executeQuery("""
                    SELECT c.table_name, min(k.column_name), count(*) FROM information_schema.table_constraints c
                    JOIN information_schema.key_column_usage k ON k.constraint_name = c.constraint_name AND k.table_schema = c.table_schema
                    WHERE c.table_schema = '%s' AND c.constraint_type = 'PRIMARY KEY' GROUP BY c.table_name""".formatted(schema))) {
                while (r.next()) {
                    if (r.getInt(3) == 1) {
                        keyColumn.put(r.getString(1), r.getString(2));
                    }
                }
            }
        }
        if (tables.isEmpty()) {
            throw new BadInput("Tables: write at least one CREATE TABLE.");
        }
        tables.forEach((t, c) -> snapshotSql.put(t, "SELECT " + (c.isEmpty() ? "1" : "\"" + String.join("\", \"", c) + "\"") + " FROM \"" + t + "\""));
        resetSql = "SET session_replication_role = replica;"
                + tables.keySet().stream().map(n -> "DELETE FROM \"" + n + "\";").collect(Collectors.joining()) + "SET session_replication_role = origin";
        reset();
        snapshot();
    }

    static void refuseHeavy(String sql, String where) {
        var m = REFUSED.matcher(sql);
        if (m.find()) {
            throw new BadInput(where + ": " + m.group().toUpperCase() + " is not allowed on this shared machine.");
        }
    }

    void reset() throws SQLException {
        for (Connection c : consumer) {
            if (!c.getAutoCommit()) {
                c.rollback();
                c.setAutoCommit(true);
            }
        }
        try (Statement s = admin.createStatement()) {
            s.execute(resetSql);
        }
        try (Statement s = consumer[0].createStatement()) {
            for (String sql : seeds) {
                s.executeUpdate(sql);
            }
        }
    }

    /** The rows of each table, without clock and generated number columns. */
    Map<String, List<String>> snapshot() throws SQLException {
        Map<String, List<String>> out = new TreeMap<>();
        try (Statement s = admin.createStatement()) {
            for (var t : snapshotSql.entrySet()) {
                List<String> rows = new ArrayList<>();
                try (ResultSet r = s.executeQuery(t.getValue())) {
                    int n = r.getMetaData().getColumnCount();
                    while (r.next()) {
                        List<String> cells = new ArrayList<>();
                        for (int i = 1; i <= n; i++) {
                            cells.add(tables.get(t.getKey()).isEmpty() ? "a row" : tables.get(t.getKey()).get(i - 1) + " " + r.getString(i));
                        }
                        rows.add(String.join(", ", cells));
                        if (rows.size() > 500) {
                            throw new BadInput("Table " + t.getKey() + " grows past 500 rows.");
                        }
                    }
                }
                rows.sort(null);
                out.put(t.getKey(), rows);
            }
        }
        return out;
    }

    /** Runs one statement of the handler. Changes give a Long, queries a list of rows. */
    static Object run(Connection c, String sql, List<Object> args, boolean query, int line) throws SQLException {
        String clean = COMMENT.matcher(sql).replaceAll(" ").strip().replaceFirst(";$", "");
        // A second statement could lift the time limit of the first one.
        if (clean.replaceAll("'[^']*'", "").contains(";")) {
            throw new BadInput(line, "write one statement for each call.");
        }
        String word = clean.toUpperCase();
        if (query ? !word.startsWith("SELECT") : !(word.startsWith("INSERT") || word.startsWith("UPDATE") || word.startsWith("DELETE"))) {
            throw new BadInput(line, query ? "a query has to start with SELECT." : "update() takes INSERT, UPDATE or DELETE.");
        }
        refuseHeavy(clean, "Line " + line);
        try (PreparedStatement p = c.prepareStatement(clean)) {
            for (int i = 0; i < args.size(); i++) {
                p.setObject(i + 1, args.get(i));
            }
            if (!query) {
                return (long) p.executeUpdate();
            }
            p.setMaxRows(MAX_ROWS);
            List<Map<String, Object>> rows = new ArrayList<>();
            try (ResultSet r = p.executeQuery()) {
                ResultSetMetaData m = r.getMetaData();
                while (r.next()) {
                    Map<String, Object> row = new LinkedHashMap<>();
                    for (int i = 1; i <= m.getColumnCount(); i++) {
                        row.put(m.getColumnLabel(i).toLowerCase(), value(r.getObject(i)));
                    }
                    rows.add(row);
                }
            }
            return rows;
        }
    }

    private static Object value(Object o) {
        return switch (o) {
            case null -> null;
            case Integer i -> i.longValue();
            case Short s -> s.longValue();
            case Long l -> l;
            case Boolean b -> b;
            case Double d -> d;
            case java.math.BigDecimal d -> d;
            default -> o.toString();
        };
    }

    static String first(String message) {
        String line = String.valueOf(message).split("\n")[0].replaceFirst("^ERROR: ", "").strip();
        return line.length() > 220 ? line.substring(0, 220) + "..." : line;
    }

    @Override
    public void close() {
        try {
            if (admin != null) {
                for (Connection c : consumer) {
                    shut(c);
                }
                try (Statement s = admin.createStatement()) {
                    s.execute("SET client_min_messages = error; DROP SCHEMA IF EXISTS " + schema + " CASCADE");
                }
            }
        } catch (SQLException ignored) {
            // clean() removes what is left at the next start.
        }
        for (Connection c : consumer) {
            shut(c);
        }
        shut(admin);
    }

    private static void shut(Connection c) {
        try {
            if (c != null) {
                c.close();
            }
        } catch (SQLException ignored) {
            // A connection that cannot be closed is gone already.
        }
    }
}
