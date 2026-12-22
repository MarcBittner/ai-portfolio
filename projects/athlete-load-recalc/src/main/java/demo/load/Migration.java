package demo.load;

import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Transactional;

/** Moves session values from XML into a typed column, in batches, while both read paths keep working. */
@Component
public class Migration {
    public record Status(long total, long migrated, long remaining, long unreadable, List<Map<String, Object>> examples) {}

    public record Parity(int athletes, int mismatches) {}

    private final JdbcTemplate db;
    private final Readiness readiness;
    private final Metrics metrics;

    Migration(JdbcTemplate db, Readiness readiness, Metrics metrics) {
        this.db = db;
        this.readiness = readiness;
        this.metrics = metrics;
    }

    @Transactional
    public int migrate(int batch) {
        long start = System.nanoTime();
        List<Object[]> updates = new ArrayList<>();
        db.query("SELECT id, form_xml FROM session_record WHERE NOT migrated ORDER BY id LIMIT ? FOR UPDATE SKIP LOCKED", rs -> {
            FormParser.Parsed p = FormParser.parse(rs.getString(2));
            updates.add(new Object[] {p.load(), p.error(), rs.getLong(1)});
        }, batch);
        db.batchUpdate("UPDATE session_record SET load_au = ?, migrate_error = ?, migrated = true WHERE id = ?", updates);
        metrics.record("Migration batch", (System.nanoTime() - start) / 1e6);
        return updates.size();
    }

    /** An edit from a screen that only knows the XML column. */
    public long correctTheOldWay() {
        Long id = db.queryForObject("""
            SELECT id FROM session_record WHERE athlete_id = 1 AND migrate_error IS NULL
            ORDER BY recorded_on DESC LIMIT 1""", Long.class);
        db.update("""
            UPDATE session_record SET form_xml = '<form v="1"><mins>' || (60 + floor(random() * 120))::int
              || '</mins><effort>8</effort></form>' WHERE id = ?""", id);
        db.update("UPDATE athlete SET data_version = data_version + 1 WHERE id = 1");
        return id;
    }

    public Status status() {
        Map<String, Object> c = db.queryForMap("""
            SELECT count(*) AS total, count(*) FILTER (WHERE migrated) AS migrated,
                   count(*) FILTER (WHERE migrate_error IS NOT NULL) AS unreadable FROM session_record""");
        long total = (Long) c.get("total");
        long done = (Long) c.get("migrated");
        return new Status(total, done, total - done, (Long) c.get("unreadable"), db.queryForList("""
            SELECT id, athlete_id, recorded_on::text AS recorded_on, migrate_error AS reason
            FROM session_record WHERE migrate_error IS NOT NULL ORDER BY id LIMIT 5"""));
    }

    public Parity parity() {
        long start = System.nanoTime();
        int mismatches = 0;
        List<Integer> ids = readiness.allIds();
        for (int id : ids) {
            Readiness.Load a = readiness.oldLoad(id);
            Readiness.Load b = readiness.newLoad(id);
            if (Math.abs(a.acute() - b.acute()) > 1e-6 || Math.abs(a.chronic() - b.chronic()) > 1e-6) mismatches++;
        }
        metrics.record("Old and new path comparison", (System.nanoTime() - start) / 1e6);
        return new Parity(ids.size(), mismatches);
    }
}
