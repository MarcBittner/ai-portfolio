package matcher;

import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.LocalDate;
import java.util.List;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Service;
import org.springframework.transaction.support.TransactionTemplate;

/** Takes queued reviews one at a time; SKIP LOCKED lets more instances share the queue. */
@Service
public class Worker {
    private static final Logger log = LoggerFactory.getLogger(Worker.class);
    static final int MAX_ATTEMPTS = 5;

    private final JdbcClient db;
    private final TransactionTemplate tx;

    Worker(JdbcClient db, TransactionTemplate tx) {
        this.db = db;
        this.tx = tx;
    }

    public int drain() {
        int done = 0;
        while (runOne()) done++;
        return done;
    }

    boolean runOne() {
        Long[] claimed = new Long[1];
        try {
            return Boolean.TRUE.equals(tx.execute(status -> {
                var id = db.sql("SELECT review_id FROM match_job WHERE state = 'queued' AND run_after <= now() ORDER BY run_after, review_id LIMIT 1 FOR UPDATE SKIP LOCKED")
                        .query(Long.class).optional();
                if (id.isEmpty()) return false;
                claimed[0] = id.get();
                match(id.get());
                db.sql("DELETE FROM match_job WHERE review_id = ?").param(id.get()).update();
                return true;
            }));
        } catch (RuntimeException e) {
            if (claimed[0] == null) throw e;
            log.warn("matching review {} failed", claimed[0], e);
            db.sql("""
                    UPDATE match_job SET attempts = attempts + 1, last_error = ?,
                      state = CASE WHEN attempts + 1 >= ? THEN 'dead' ELSE 'queued' END,
                      run_after = now() + make_interval(secs => power(2, attempts)::int)
                    WHERE review_id = ?""").params(String.valueOf(e.getMessage()), MAX_ATTEMPTS, claimed[0]).update();
            return true;
        }
    }

    private void match(long reviewId) {
        var row = db.sql("SELECT author, body, store, posted_on, decided_by FROM review WHERE id = ? FOR UPDATE").param(reviewId)
                .query((rs, n) -> new Pending(new Matcher.Review(rs.getString(1), rs.getString(2), rs.getString(3), rs.getObject(4, LocalDate.class)), rs.getString(5)))
                .single();
        // A person's answer stands even when the review is edited later.
        if (row.decidedBy() != null) return;
        List<Matcher.Visit> visits = db.sql("SELECT * FROM visit WHERE id NOT IN (SELECT visit_id FROM review WHERE visit_id IS NOT NULL AND id <> ?)")
                .param(reviewId).query((rs, n) -> visit(rs)).list();
        List<Matcher.Scored> ranked = Matcher.rank(row.review(), visits);
        db.sql("DELETE FROM candidate WHERE review_id = ?").param(reviewId).update();
        for (Matcher.Scored s : ranked) {
            db.sql("INSERT INTO candidate VALUES (?, ?, ?, ?)")
                    .params(reviewId, s.visitId(), s.score(), String.join("; ", s.reasons())).update();
        }
        Matcher.Verdict verdict = Matcher.decide(ranked);
        db.sql("UPDATE review SET status = ?, visit_id = ? WHERE id = ?")
                .params(java.util.Arrays.asList(verdict.status(), verdict.visitId(), reviewId)).update();
    }

    private record Pending(Matcher.Review review, String decidedBy) {}

    private static Matcher.Visit visit(ResultSet rs) throws SQLException {
        return new Matcher.Visit(rs.getString("id"), rs.getString("kind"), rs.getString("store"), rs.getString("customer"),
                rs.getString("vehicle"), rs.getString("staff"), rs.getString("work"), rs.getObject("closed_on", LocalDate.class));
    }

    @Configuration
    @ConditionalOnProperty(name = "worker.enabled", havingValue = "true", matchIfMissing = true)
    static class Schedule {
        @Bean
        Object workerTick(Worker worker) {
            return new Object() {
                @Scheduled(fixedDelay = 500)
                public void tick() {
                    worker.drain();
                }
            };
        }
    }
}
