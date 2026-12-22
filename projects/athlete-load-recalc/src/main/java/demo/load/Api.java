package demo.load;

import java.util.List;
import java.util.Map;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.support.TransactionTemplate;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class Api {
    private final JdbcTemplate db;
    private final Store store;
    private final Readiness readiness;
    private final Migration migration;
    private final RecalcQueue queue;
    private final Metrics metrics;
    private final TransactionTemplate tx;

    Api(JdbcTemplate db, Store store, Readiness readiness, Migration migration, RecalcQueue queue, Metrics metrics,
            TransactionTemplate tx) {
        this.tx = tx;
        this.db = db;
        this.store = store;
        this.readiness = readiness;
        this.migration = migration;
        this.queue = queue;
        this.metrics = metrics;
    }

    @GetMapping("/health")
    Map<String, Object> health() {
        return Map.of("ok", db.queryForObject("SELECT 1", Integer.class) == 1);
    }

    @GetMapping("/api/board")
    Readiness.Board board(@RequestParam String squad, @RequestParam(defaultValue = "new") String path) {
        requireSquad(squad);
        return readiness.board(squad, path.equals("old"));
    }

    @GetMapping("/api/migration")
    Migration.Status migrationStatus() {
        return migration.status();
    }

    @PostMapping("/api/migration/batch")
    Migration.Status migrate() {
        migration.migrate(5000);
        return migration.status();
    }

    @PostMapping("/api/migration/old-edit")
    Map<String, Object> oldEdit() {
        return Map.of("record", migration.correctTheOldWay());
    }

    @PostMapping("/api/migration/parity")
    Migration.Parity parity() {
        return migration.parity();
    }

    /** Adds today's match session for a squad, then recalculates inside this request or through the queue. */
    @PostMapping("/api/match-day")
    Map<String, Object> matchDay(@RequestParam String squad, @RequestParam String mode) {
        requireSquad(squad);
        long start = System.nanoTime();
        List<Integer> ids = db.queryForList("SELECT id FROM athlete WHERE squad = ? ORDER BY id", Integer.class, squad);
        boolean inline = mode.equals("inline");
        tx.executeWithoutResult(status -> {
            db.queryForList("SELECT pg_advisory_xact_lock(hashtext(?))", squad);
            // One match record per athlete per day: a resent import corrects it instead of doubling the load.
            db.update("""
                DELETE FROM session_record WHERE recorded_on = ? AND form_xml LIKE '%<type>match</type>%'
                  AND athlete_id IN (SELECT id FROM athlete WHERE squad = ?)""", Store.TODAY, squad);
            db.update("""
                INSERT INTO session_record (athlete_id, recorded_on, form_xml, load_au, migrated)
                SELECT id, ?, '<form v="3"><type>match</type><duration>95</duration><rpe>8</rpe></form>', 95 * 8, true
                FROM athlete WHERE squad = ?""", Store.TODAY, squad);
            db.update("UPDATE athlete SET data_version = data_version + 1 WHERE squad = ?", squad);
            if (!inline) queue.enqueue(ids);
        });
        if (inline) ids.forEach(queue::calculate);
        double millis = (System.nanoTime() - start) / 1e6;
        metrics.record(inline ? "Match day import, calculated in the request" : "Match day import, queued", millis);
        return Map.of("athletes", ids.size(), "mode", inline ? "inline" : "queued", "millis", millis);
    }

    @GetMapping("/api/queue")
    Map<String, Object> queueState() {
        return queue.state();
    }

    @PostMapping("/api/queue/fault")
    Map<String, Object> fault(@RequestParam RecalcQueue.Fault kind, @RequestParam String squad) {
        requireSquad(squad);
        queue.faultAthlete = db.queryForObject("SELECT min(id) FROM athlete WHERE squad = ?", Integer.class, squad);
        queue.fault = kind;
        return Map.of("fault", kind);
    }

    @PostMapping("/api/queue/requeue")
    Map<String, Object> requeue() {
        return Map.of("requeued", queue.requeueFailed());
    }

    @GetMapping("/api/baselines")
    List<Metrics.Baseline> baselines() {
        return metrics.baselines();
    }

    @PostMapping("/api/reset")
    Map<String, Object> reset() {
        queue.fault = RecalcQueue.Fault.NONE;
        store.reset();
        metrics.clear();
        return Map.of("ok", true);
    }

    private void requireSquad(String squad) {
        if (db.queryForObject("SELECT count(*) FROM athlete WHERE squad = ?", Integer.class, squad) == 0) {
            throw new org.springframework.web.server.ResponseStatusException(org.springframework.http.HttpStatus.NOT_FOUND, "no such squad");
        }
    }
}
