package demo.load;

import jakarta.annotation.PostConstruct;
import jakarta.annotation.PreDestroy;
import java.util.List;
import java.util.Map;
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.TimeUnit;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Component;

/** A job queue in PostgreSQL, worked by threads that serve no web requests. */
@Component
public class RecalcQueue {
    public enum Fault { NONE, FIRST_ATTEMPT, ONE_ATHLETE }

    static final int MAX_ATTEMPTS = 3;
    static final int LEASE_SECONDS = 30;

    record Job(long id, int athleteId, int attempts) {}

    private final JdbcTemplate db;
    private final Store store;
    private final Readiness readiness;
    private final Metrics metrics;
    private final int workers;
    private ScheduledExecutorService pool;
    volatile Fault fault = Fault.NONE;
    volatile int faultAthlete = 0;
    volatile long retryMillis = 1000;

    RecalcQueue(JdbcTemplate db, Store store, Readiness readiness, Metrics metrics, @Value("${recalc.workers:2}") int workers) {
        this.db = db;
        this.store = store;
        this.readiness = readiness;
        this.metrics = metrics;
        this.workers = workers;
    }

    @PostConstruct
    void start() {
        if (workers == 0) return;
        pool = Executors.newScheduledThreadPool(workers);
        for (int i = 0; i < workers; i++) pool.scheduleWithFixedDelay(this::drain, 200, 200, TimeUnit.MILLISECONDS);
    }

    @PreDestroy
    void stop() {
        if (pool != null) pool.shutdownNow();
    }

    private void drain() {
        try {
            while (workOne()) { }
        } catch (RuntimeException e) {
            LoggerFactory.getLogger(RecalcQueue.class).warn("worker: {}", e.toString());
        }
    }

    /** At most one waiting job per athlete, so a burst of edits costs one calculation. */
    public int enqueue(List<Integer> athleteIds) {
        return db.update(c -> {
            var ps = c.prepareStatement("""
                INSERT INTO recalc_job (athlete_id) SELECT unnest(?::int[])
                ON CONFLICT (athlete_id) WHERE state = 'queued' DO NOTHING""");
            ps.setArray(1, c.createArrayOf("int4", athleteIds.toArray()));
            return ps;
        });
    }

    boolean workOne() {
        store.resetLock.readLock().lock();
        try {
            List<Job> claimed = db.query("""
                UPDATE recalc_job SET state = 'running', attempts = attempts + 1, locked_at = now()
                WHERE id = (SELECT id FROM recalc_job
                            WHERE (state = 'queued' AND run_after <= now())
                               OR (state = 'running' AND locked_at < now() - make_interval(secs => ?))
                            ORDER BY id LIMIT 1 FOR UPDATE SKIP LOCKED)
                RETURNING id, athlete_id, attempts""",
                    (rs, i) -> new Job(rs.getLong(1), rs.getInt(2), rs.getInt(3)), LEASE_SECONDS);
            if (claimed.isEmpty()) return false;
            run(claimed.get(0));
            return true;
        } finally {
            store.resetLock.readLock().unlock();
        }
    }

    private void run(Job job) {
        long start = System.nanoTime();
        try {
            if (fault == Fault.FIRST_ATTEMPT && job.attempts() == 1) throw new IllegalStateException("injected: connection dropped");
            if (fault == Fault.ONE_ATHLETE && job.athleteId() == faultAthlete) throw new IllegalStateException("injected: this athlete's data always fails");
            calculate(job.athleteId());
            db.update("UPDATE recalc_job SET state = 'done', last_error = NULL WHERE id = ?", job.id());
            metrics.record("Queued recalculation, one athlete", (System.nanoTime() - start) / 1e6);
        } catch (RuntimeException e) {
            // A newer waiting job for the athlete replaces this retry: the unique index allows only one.
            db.update("""
                UPDATE recalc_job j SET last_error = ?, run_after = now() + ? * interval '1 millisecond',
                  state = CASE WHEN j.attempts >= ? THEN 'failed'
                               WHEN EXISTS (SELECT 1 FROM recalc_job n WHERE n.athlete_id = j.athlete_id AND n.state = 'queued') THEN 'done'
                               ELSE 'queued' END
                WHERE id = ?""", e.getMessage(), retryMillis << (job.attempts() - 1), MAX_ATTEMPTS, job.id());
        }
    }

    /** Idempotent: recomputes from the records, and never lets an older result overwrite a newer one. */
    public void calculate(int athleteId) {
        Long version = db.queryForObject("SELECT data_version FROM athlete WHERE id = ?", Long.class, athleteId);
        Readiness.Load load = readiness.oldLoad(athleteId);
        db.update("""
            INSERT INTO athlete_load (athlete_id, acute, chronic, data_version) VALUES (?, ?, ?, ?)
            ON CONFLICT (athlete_id) DO UPDATE SET acute = excluded.acute, chronic = excluded.chronic,
              data_version = excluded.data_version, computed_at = now()
            WHERE athlete_load.data_version <= excluded.data_version""", athleteId, load.acute(), load.chronic(), version);
    }

    public int requeueFailed() {
        return db.update("""
            UPDATE recalc_job j SET state = 'queued', attempts = 0, run_after = now()
            WHERE state = 'failed'
              AND id = (SELECT max(id) FROM recalc_job f WHERE f.athlete_id = j.athlete_id AND f.state = 'failed')
              AND NOT EXISTS (SELECT 1 FROM recalc_job n WHERE n.athlete_id = j.athlete_id AND n.state = 'queued')""");
    }

    public Map<String, Object> state() {
        return db.queryForMap("""
            SELECT count(*) FILTER (WHERE state = 'queued') AS queued,
                   count(*) FILTER (WHERE state = 'running') AS running,
                   count(*) FILTER (WHERE state = 'done') AS done,
                   count(*) FILTER (WHERE state = 'failed') AS failed,
                   count(*) FILTER (WHERE attempts > 1) AS retried,
                   (SELECT last_error FROM recalc_job WHERE last_error IS NOT NULL ORDER BY id DESC LIMIT 1) AS "lastError"
            FROM recalc_job""");
    }
}
