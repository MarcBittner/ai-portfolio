package matcher;

import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import org.springframework.boot.context.event.ApplicationReadyEvent;
import org.springframework.context.event.EventListener;
import org.springframework.core.io.ClassPathResource;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.server.ResponseStatusException;

@Service
public class Store {
    private final JdbcClient db;
    private final Providers providers;
    private final List<Matcher.Visit> visits;

    Store(JdbcClient db, Providers providers, ObjectMapper json) throws IOException {
        this.db = db;
        this.providers = providers;
        this.visits = json.readValue(new ClassPathResource("seed/visits.json").getInputStream(), new TypeReference<>() {});
    }

    @EventListener(ApplicationReadyEvent.class)
    public void seed() {
        for (Matcher.Visit v : visits) {
            db.sql("INSERT INTO visit VALUES (?, ?, ?, ?, ?, ?, ?, ?) ON CONFLICT (id) DO NOTHING")
                    .params(v.id(), v.kind(), v.store(), v.customer(), v.vehicle(), v.staff(), v.work(), v.closedOn()).update();
        }
    }

    @Transactional
    public void reset() {
        db.sql("TRUNCATE candidate, match_job, review, source_cursor, sync_run, set_aside, visit RESTART IDENTITY").update();
        seed();
        providers.reset();
    }

    /** A null visit means none of the suggestions; repeating the same answer changes nothing. */
    @Transactional
    public void decide(long reviewId, String visitId) {
        var review = db.sql("SELECT status, visit_id, decided_by FROM review WHERE id = ? FOR UPDATE").param(reviewId)
                .query().listOfRows().stream().findFirst()
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "no such review"));
        if (review.get("decided_by") != null && java.util.Objects.equals(review.get("visit_id"), visitId)) return;
        if (!"review".equals(review.get("status"))) {
            throw new ResponseStatusException(HttpStatus.CONFLICT, "this review is not waiting for a person");
        }
        if (visitId != null) {
            boolean offered = db.sql("SELECT count(*) FROM candidate WHERE review_id = ? AND visit_id = ?")
                    .params(reviewId, visitId).query(Integer.class).single() == 1;
            if (!offered) throw new ResponseStatusException(HttpStatus.UNPROCESSABLE_ENTITY, "that visit was not suggested for this review");
            boolean taken = db.sql("SELECT count(*) FROM review WHERE visit_id = ?").param(visitId).query(Integer.class).single() > 0;
            if (taken) throw new ResponseStatusException(HttpStatus.CONFLICT, "another review is already linked to that visit");
        }
        db.sql("UPDATE review SET status = ?, visit_id = ?, decided_by = 'person' WHERE id = ?")
                .params(java.util.Arrays.asList(visitId == null ? "unmatched" : "matched", visitId, reviewId)).update();
    }

    public Map<String, Object> board() {
        var out = new LinkedHashMap<String, Object>();
        var candidates = db.sql("""
                SELECT c.review_id AS "reviewId", c.visit_id AS "visitId", c.score, c.reasons, v.kind, v.customer, v.vehicle, v.staff, v.work, v.closed_on::text AS "closedOn"
                FROM candidate c JOIN visit v ON v.id = c.visit_id ORDER BY c.review_id, c.score DESC, c.visit_id""").query().listOfRows();
        var reviews = db.sql("""
                SELECT r.id, r.source, r.external_id AS "externalId", r.author, r.rating, r.body, r.store, r.posted_on::text AS "postedOn",
                       r.status, r.visit_id AS "visitId", r.decided_by AS "decidedBy", v.staff, v.vehicle, v.work
                FROM review r LEFT JOIN visit v ON v.id = r.visit_id ORDER BY r.rating, r.posted_on DESC, r.id""").query().listOfRows();
        for (var r : reviews) {
            r.put("candidates", candidates.stream().filter(c -> c.get("reviewId").equals(r.get("id"))).toList());
        }
        out.put("reviews", reviews);
        out.put("staff", db.sql("""
                SELECT v.staff, v.kind, v.store, count(*) AS reviews, round(avg(r.rating), 1) AS "averageStars",
                       count(*) FILTER (WHERE r.rating <= 2) AS low
                FROM review r JOIN visit v ON v.id = r.visit_id GROUP BY v.staff, v.kind, v.store ORDER BY avg(r.rating), v.staff""").query().listOfRows());
        out.put("runs", db.sql("""
                SELECT source, to_char(started_at AT TIME ZONE 'UTC', 'HH24:MI:SS') AS "startedUtc", added, updated, unchanged, set_aside AS "setAside", retries, error
                FROM sync_run ORDER BY id DESC LIMIT 8""").query().listOfRows());
        out.put("setAside", db.sql("SELECT source, external_id AS \"externalId\", reason FROM set_aside ORDER BY 1, 2").query().listOfRows());
        out.put("queue", db.sql("SELECT count(*) FILTER (WHERE state = 'queued') AS queued, count(*) FILTER (WHERE state = 'dead') AS dead FROM match_job").query().singleRow());
        out.put("visits", visits.size());
        return out;
    }
}
