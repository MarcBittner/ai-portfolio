package labfeed;

import java.net.URI;
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;
import java.sql.Timestamp;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.List;
import java.util.Properties;

/**
 * Exactly once in effect: a record's message id and what it changes are written in one transaction,
 * and the Kafka offset is committed only afterwards.
 */
final class Store implements AutoCloseable {
    enum Outcome { STORED, OLDER, DUPLICATE, HELD, SET_ASIDE }

    record Counts(long stored, long setAside, long held, long feed, long feedDistinct, long redelivered) {
        long doubles() {
            return feed - feedDistinct;
        }
    }

    record Aside(String messageId, String patient, int partition, long offset, String reason, String waitingBehind) {}

    private final Connection connection;
    private final String session;

    static Connection connect(String url, String applicationName) throws SQLException {
        URI u = URI.create(url);
        String[] login = u.getUserInfo().split(":", 2);
        Properties p = new Properties();
        p.setProperty("user", login[0]);
        p.setProperty("password", login.length > 1 ? login[1] : "");
        p.setProperty("ApplicationName", applicationName);
        return DriverManager.getConnection("jdbc:postgresql://" + u.getHost() + ":" + u.getPort() + u.getPath(), p);
    }

    static void createSchema(Connection c) throws SQLException {
        try (Statement s = c.createStatement()) {
            s.execute("""
                    SELECT pg_advisory_lock(7);
                    CREATE TABLE IF NOT EXISTS pipeline (session text PRIMARY KEY, writes bigint NOT NULL DEFAULT 0, redelivered bigint NOT NULL DEFAULT 0);
                    CREATE TABLE IF NOT EXISTS processed (session text, message_id text, patient text NOT NULL, outcome text NOT NULL, PRIMARY KEY (session, message_id));
                    CREATE TABLE IF NOT EXISTS resource (session text, type text, id text, patient text NOT NULL, last_updated timestamptz NOT NULL, body text NOT NULL, PRIMARY KEY (session, type, id));
                    CREATE TABLE IF NOT EXISTS care_team_feed (seq bigserial PRIMARY KEY, session text NOT NULL, message_id text NOT NULL, patient text NOT NULL);
                    CREATE TABLE IF NOT EXISTS set_aside (seq bigserial PRIMARY KEY, session text NOT NULL, message_id text NOT NULL, patient text NOT NULL, part int NOT NULL, off bigint NOT NULL, reason text NOT NULL, waiting_behind text, body text NOT NULL);
                    CREATE INDEX IF NOT EXISTS set_aside_patient ON set_aside (session, patient);
                    CREATE INDEX IF NOT EXISTS feed_session ON care_team_feed (session);
                    SELECT pg_advisory_unlock(7);
                    """);
        }
    }

    Store(Connection connection, String session) throws SQLException {
        this.connection = connection;
        this.session = session;
        connection.setAutoCommit(true);
        update("INSERT INTO pipeline (session) VALUES (?) ON CONFLICT DO NOTHING", session);
        connection.setAutoCommit(false);
    }

    Outcome apply(Message m) throws SQLException, BadRecord {
        boolean done = false;
        try {
            Outcome outcome = write(m);
            connection.commit();
            done = true;
            return outcome;
        } finally {
            if (!done) {
                connection.rollback();
            }
        }
    }

    private Outcome write(Message m) throws SQLException, BadRecord {
        update("UPDATE pipeline SET writes = writes + 1 WHERE session = ?", session);
        if (seen(m.id())) {
            update("UPDATE pipeline SET redelivered = redelivered + 1 WHERE session = ?", session);
            return Outcome.DUPLICATE;
        }
        String behind = waitingFor(m.patient());
        if (behind != null) {
            aside(m, "waits behind " + behind, behind, Outcome.HELD);
            return Outcome.HELD;
        }
        Resource r = Resource.parse(m.body());
        int newer = update("""
                INSERT INTO resource (session, type, id, patient, last_updated, body) VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT (session, type, id) DO UPDATE SET last_updated = excluded.last_updated, body = excluded.body, patient = excluded.patient
                WHERE resource.last_updated < excluded.last_updated""",
                session, r.type(), r.id(), r.patient(), r.lastUpdated().atOffset(ZoneOffset.UTC), m.body());
        Outcome outcome = newer == 1 ? Outcome.STORED : Outcome.OLDER;
        update("INSERT INTO processed (session, message_id, patient, outcome) VALUES (?, ?, ?, ?)",
                session, m.id(), m.patient(), outcome.name());
        if (newer == 1) {
            update("INSERT INTO care_team_feed (session, message_id, patient) VALUES (?, ?, ?)",
                    session, m.id(), m.patient());
        }
        return outcome;
    }

    Outcome setAside(Message m, String reason) throws SQLException {
        boolean done = false;
        try {
            update("UPDATE pipeline SET writes = writes + 1 WHERE session = ?", session);
            Outcome outcome = Outcome.DUPLICATE;
            if (!seen(m.id())) {
                aside(m, reason, null, Outcome.SET_ASIDE);
                outcome = Outcome.SET_ASIDE;
            }
            connection.commit();
            done = true;
            return outcome;
        } finally {
            if (!done) {
                connection.rollback();
            }
        }
    }

    private void aside(Message m, String reason, String behind, Outcome outcome) throws SQLException {
        update("INSERT INTO processed (session, message_id, patient, outcome) VALUES (?, ?, ?, ?)",
                session, m.id(), m.patient(), outcome.name());
        update("INSERT INTO set_aside (session, message_id, patient, part, off, reason, waiting_behind, body) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                session, m.id(), m.patient(), m.partition(), m.offset(), reason, behind, m.body());
    }

    private boolean seen(String messageId) throws SQLException {
        return one("SELECT 1 FROM processed WHERE session = ? AND message_id = ?", session, messageId) != null;
    }

    private String waitingFor(String patient) throws SQLException {
        return (String) one("SELECT message_id FROM set_aside WHERE session = ? AND patient = ? AND waiting_behind IS NULL ORDER BY seq LIMIT 1",
                session, patient);
    }

    Counts counts() throws SQLException {
        try (PreparedStatement s = prepare("""
                SELECT (SELECT count(*) FROM processed WHERE session = ? AND outcome IN ('STORED', 'OLDER')),
                       (SELECT count(*) FROM set_aside WHERE session = ?),
                       (SELECT count(*) FROM set_aside WHERE session = ? AND waiting_behind IS NOT NULL),
                       (SELECT count(*) FROM care_team_feed WHERE session = ?),
                       (SELECT count(DISTINCT message_id) FROM care_team_feed WHERE session = ?),
                       (SELECT redelivered FROM pipeline WHERE session = ?)""",
                session, session, session, session, session, session);
                ResultSet r = s.executeQuery()) {
            r.next();
            return new Counts(r.getLong(1), r.getLong(2), r.getLong(3), r.getLong(4), r.getLong(5), r.getLong(6));
        } finally {
            endRead();
        }
    }

    List<String> messageIds() throws SQLException {
        try (PreparedStatement s = prepare("SELECT message_id FROM processed WHERE session = ?", session);
                ResultSet r = s.executeQuery()) {
            List<String> out = new ArrayList<>();
            while (r.next()) {
                out.add(r.getString(1));
            }
            return out;
        } finally {
            endRead();
        }
    }

    List<Aside> setAsideList(int limit) throws SQLException {
        try (PreparedStatement s = prepare(
                "SELECT message_id, patient, part, off, reason, waiting_behind FROM set_aside WHERE session = ? ORDER BY seq LIMIT ?",
                session, limit);
                ResultSet r = s.executeQuery()) {
            List<Aside> out = new ArrayList<>();
            while (r.next()) {
                out.add(new Aside(r.getString(1), r.getString(2), r.getInt(3), r.getLong(4), r.getString(5), r.getString(6)));
            }
            return out;
        } finally {
            endRead();
        }
    }

    Instant updatedAt(String type, String id) throws SQLException {
        try {
            Object t = one("SELECT last_updated FROM resource WHERE session = ? AND type = ? AND id = ?", session, type, id);
            return t == null ? null : ((Timestamp) t).toInstant();
        } finally {
            endRead();
        }
    }

    void forget() throws SQLException {
        for (String table : List.of("pipeline", "processed", "resource", "care_team_feed", "set_aside")) {
            update("DELETE FROM " + table + " WHERE session = ?", session);
        }
        connection.commit();
    }

    private void endRead() throws SQLException {
        if (!connection.getAutoCommit()) {
            connection.commit();
        }
    }

    private PreparedStatement prepare(String sql, Object... values) throws SQLException {
        PreparedStatement s = connection.prepareStatement(sql);
        for (int i = 0; i < values.length; i++) {
            s.setObject(i + 1, values[i]);
        }
        return s;
    }

    private int update(String sql, Object... values) throws SQLException {
        try (PreparedStatement s = prepare(sql, values)) {
            return s.executeUpdate();
        }
    }

    private Object one(String sql, Object... values) throws SQLException {
        try (PreparedStatement s = prepare(sql, values); ResultSet r = s.executeQuery()) {
            return r.next() ? r.getObject(1) : null;
        }
    }

    @Override
    public void close() throws SQLException {
        connection.close();
    }
}
