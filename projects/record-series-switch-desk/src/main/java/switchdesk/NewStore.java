package switchdesk;

import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.Instant;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;

final class NewStore extends Store {
    record Copy(String next, String state, String rules) {}

    record Pending(String id, long upTo, int edits, String reason) {}

    record Event(String at, String text) {}

    record Decided(String id, Decision decision, String reason) {}

    private static final String COLUMNS = "id, series, title, date_text, access, file_name, file, note, rev";

    NewStore() {
        super("""
            CREATE TABLE record (
              id VARCHAR(10) PRIMARY KEY, series CHAR(2) NOT NULL, title VARCHAR(400) NOT NULL, date_text VARCHAR(11) NOT NULL,
              access VARCHAR(10) NOT NULL CHECK (access IN ('OPEN', 'PART', 'CLOSED', 'YEARS_75')),
              file_name VARCHAR(40) NOT NULL, file VARBINARY(4000) NOT NULL, note VARCHAR(200), rev INT NOT NULL);
            CREATE INDEX record_series ON record (series, id);
            CREATE TABLE series_state (
              series CHAR(2) PRIMARY KEY, answering VARCHAR(3) NOT NULL, rules VARCHAR(200) NOT NULL,
              copy_next VARCHAR(10), copy_state VARCHAR(8) NOT NULL, copy_rules VARCHAR(200) NOT NULL);
            CREATE TABLE decision (id VARCHAR(10) PRIMARY KEY, series CHAR(2) NOT NULL, decision VARCHAR(20) NOT NULL, reason VARCHAR(200) NOT NULL);
            CREATE TABLE outbox (seq BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY, series CHAR(2) NOT NULL, id VARCHAR(10) NOT NULL, reason VARCHAR(300));
            CREATE TABLE event (seq BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY, series CHAR(2) NOT NULL, at VARCHAR(30) NOT NULL, text VARCHAR(600) NOT NULL)
            """);
    }

    private static NewRow map(ResultSet rs, int n) throws SQLException {
        return new NewRow(rs.getString(1), rs.getString(2), rs.getString(3), rs.getString(4), rs.getString(5), rs.getString(6),
            rs.getBytes(7), rs.getString(8), rs.getInt(9));
    }

    Map<String, NewRow> rows(String series) {
        var out = new HashMap<String, NewRow>();
        sql.sql("SELECT " + COLUMNS + " FROM record WHERE series = ?").param(series).query(NewStore::map).list().forEach(r -> out.put(r.id(), r));
        return out;
    }

    Optional<NewRow> row(String id) {
        return sql.sql("SELECT " + COLUMNS + " FROM record WHERE id = ?").param(id).query(NewStore::map).optional();
    }

    /** Writes only what changed, and never puts an older revision over a newer one. */
    boolean load(NewRow r) {
        var there = row(r.id());
        if (there.isPresent() && (there.get().rev() > r.rev() || there.get().sameContent(r))) return false;
        sql.sql("MERGE INTO record (" + COLUMNS + ") KEY (id) VALUES (?,?,?,?,?,?,?,?,?)")
            .params(java.util.Arrays.asList(r.id(), r.series(), r.title(), r.date(), r.access(), r.fileName(), r.file(), r.note(), r.rev())).update();
        return true;
    }

    /** The edit and the note that the old system still needs it are one transaction. */
    boolean edit(NewRow r, int expectedRev) {
        return inTransaction(() -> {
            int changed = sql.sql("UPDATE record SET title = ?, date_text = ?, access = ?, rev = ? WHERE id = ? AND rev = ?")
                .params(r.title(), r.date(), r.access(), r.rev(), r.id(), expectedRev).update();
            if (changed == 0) return false;
            sql.sql("INSERT INTO outbox (series, id) VALUES (?, ?)").params(r.series(), r.id()).update();
            return true;
        });
    }

    List<Pending> pending(String series) {
        return sql.sql("SELECT id, MAX(seq), COUNT(*), MAX(reason) FROM outbox WHERE series = ? GROUP BY id ORDER BY MAX(seq)").param(series)
            .query((rs, n) -> new Pending(rs.getString(1), rs.getLong(2), rs.getInt(3), rs.getString(4))).list();
    }

    void delivered(String id, long upTo) {
        sql.sql("DELETE FROM outbox WHERE id = ? AND seq <= ?").params(id, upTo).update();
    }

    void held(String id, long upTo, String reason) {
        sql.sql("UPDATE outbox SET reason = ? WHERE id = ? AND seq <= ?").params(reason, id, upTo).update();
    }

    void createSeries(String series, String answering, Rules rules, String next, String copyState) {
        sql.sql("INSERT INTO series_state VALUES (?,?,?,?,?,?)")
            .params(java.util.Arrays.asList(series, answering, rules.stored(), next, copyState, rules.stored())).update();
    }

    String answering(String series) {
        return sql.sql("SELECT answering FROM series_state WHERE series = ?").param(series).query(String.class).single();
    }

    void answering(String series, String system) {
        sql.sql("UPDATE series_state SET answering = ? WHERE series = ?").params(system, series).update();
    }

    Rules rules(String series) {
        return Rules.parse(sql.sql("SELECT rules FROM series_state WHERE series = ?").param(series).query(String.class).single());
    }

    void rules(String series, Rules rules) {
        sql.sql("UPDATE series_state SET rules = ? WHERE series = ?").params(rules.stored(), series).update();
    }

    Copy copy(String series) {
        return sql.sql("SELECT copy_next, copy_state, copy_rules FROM series_state WHERE series = ?").param(series)
            .query((rs, n) -> new Copy(rs.getString(1), rs.getString(2), rs.getString(3))).single();
    }

    void copy(String series, Copy copy) {
        sql.sql("UPDATE series_state SET copy_next = ?, copy_state = ?, copy_rules = ? WHERE series = ?")
            .params(java.util.Arrays.asList(copy.next(), copy.state(), copy.rules(), series)).update();
    }

    List<Decided> decisions(String series) {
        return sql.sql("SELECT id, decision, reason FROM decision WHERE series = ? ORDER BY id").param(series)
            .query((rs, n) -> new Decided(rs.getString(1), Decision.valueOf(rs.getString(2)), rs.getString(3))).list();
    }

    void decide(String series, Decided d) {
        sql.sql("MERGE INTO decision KEY (id) VALUES (?,?,?,?)").params(d.id(), series, d.decision().name(), d.reason()).update();
    }

    void log(String series, String text) {
        sql.sql("INSERT INTO event (series, at, text) VALUES (?,?,?)")
            .params(series, Instant.now().truncatedTo(java.time.temporal.ChronoUnit.SECONDS).toString(), text).update();
    }

    List<Event> events(String series) {
        return sql.sql("SELECT at, text FROM event WHERE series = ? ORDER BY seq DESC LIMIT 200").param(series)
            .query((rs, n) -> new Event(rs.getString(1), rs.getString(2))).list();
    }
}
