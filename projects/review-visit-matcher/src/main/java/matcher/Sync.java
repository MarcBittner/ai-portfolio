package matcher;

import com.fasterxml.jackson.databind.JsonNode;
import java.time.Duration;
import java.time.LocalDate;
import java.time.format.DateTimeParseException;
import java.util.List;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.core.env.Environment;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.stereotype.Service;
import org.springframework.transaction.support.TransactionTemplate;
import org.springframework.web.client.HttpStatusCodeException;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClient;

/** Pulls each review source page by page. Safe to run again: a review is keyed by source and its id there. */
@Service
public class Sync {
    static final List<String> SOURCES = List.of("map-listing", "dealer-board");
    private static final int MAX_ATTEMPTS = 4;

    public record Result(String source, int added, int updated, int unchanged, int setAside, int retries, String error) {}

    private static final class Tally {
        int added, updated, unchanged, setAside, retries;
    }

    private final JdbcClient db;
    private final TransactionTemplate tx;
    private final Environment env;
    private final String baseUrl;
    private final RestClient http = RestClient.create();

    Sync(JdbcClient db, TransactionTemplate tx, Environment env, @Value("${providers.base-url:}") String baseUrl) {
        this.db = db;
        this.tx = tx;
        this.env = env;
        this.baseUrl = baseUrl;
    }

    public synchronized List<Result> pullAll() {
        return SOURCES.stream().map(this::pull).toList();
    }

    private Result pull(String source) {
        Tally t = new Tally();
        String error = null;
        try {
            Integer page = db.sql("SELECT cursor FROM source_cursor WHERE source = ?").param(source)
                    .query(String.class).optional().map(Integer::valueOf).orElse(0);
            while (page != null) {
                JsonNode body = fetch(source, page, t);
                Integer next = body.get("nextPage").isNull() ? null : body.get("nextPage").asInt();
                int resumeAt = next == null ? page : next;
                // The page and the cursor commit together, so a crash repeats a page and never skips one.
                tx.executeWithoutResult(s -> {
                    body.get("reviews").forEach(r -> save(source, r, t));
                    db.sql("INSERT INTO source_cursor VALUES (?, ?) ON CONFLICT (source) DO UPDATE SET cursor = excluded.cursor")
                            .params(source, String.valueOf(resumeAt)).update();
                });
                page = next;
            }
        } catch (RuntimeException e) {
            error = e.getMessage();
        }
        db.sql("INSERT INTO sync_run (source, added, updated, unchanged, set_aside, retries, error) VALUES (?, ?, ?, ?, ?, ?, ?)")
                .params(java.util.Arrays.asList(source, t.added, t.updated, t.unchanged, t.setAside, t.retries, error)).update();
        return new Result(source, t.added, t.updated, t.unchanged, t.setAside, t.retries, error);
    }

    private JsonNode fetch(String source, int page, Tally t) {
        String base = baseUrl.isBlank() ? "http://127.0.0.1:" + env.getProperty("local.server.port") : baseUrl;
        for (int attempt = 1; ; attempt++) {
            Duration wait = Duration.ofMillis(100L << attempt);
            try {
                return http.get().uri(base + "/provider/{s}/reviews?page={p}", source, page).retrieve().body(JsonNode.class);
            } catch (HttpStatusCodeException e) {
                int code = e.getStatusCode().value();
                if (attempt == MAX_ATTEMPTS || (code != 429 && code < 500)) throw e;
                String after = e.getResponseHeaders() == null ? null : e.getResponseHeaders().getFirst("Retry-After");
                if (after != null && after.matches("\\d{1,2}")) wait = Duration.ofSeconds(Long.parseLong(after));
            } catch (ResourceAccessException e) {
                if (attempt == MAX_ATTEMPTS) throw e;
            }
            t.retries++;
            try {
                Thread.sleep(wait);
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                throw new IllegalStateException("interrupted");
            }
        }
    }

    private void save(String source, JsonNode r, Tally t) {
        String id = r.path("id").asText();
        String problem = problem(r);
        if (problem != null) {
            t.setAside++;
            db.sql("INSERT INTO set_aside VALUES (?, ?, ?, ?) ON CONFLICT (source, external_id) DO UPDATE SET reason = excluded.reason, payload = excluded.payload")
                    .params(source, id, problem, r.toString()).update();
            return;
        }
        // xmax is 0 only for a freshly inserted row; an unchanged review returns no row at all.
        var saved = db.sql("""
                INSERT INTO review (source, external_id, author, rating, body, posted_on, store)
                VALUES (?, ?, ?, ?, ?, ?::date, ?)
                ON CONFLICT (source, external_id) DO UPDATE
                  SET rating = excluded.rating, body = excluded.body
                  WHERE (review.rating, review.body) IS DISTINCT FROM (excluded.rating, excluded.body)
                RETURNING id, (xmax = 0) AS inserted""")
                .params(source, id, r.get("author").asText(), r.get("stars").asInt(), r.get("text").asText(),
                        r.get("posted").asText(), r.get("store").asText())
                .query().listOfRows();
        if (saved.isEmpty()) {
            t.unchanged++;
            return;
        }
        if ((Boolean) saved.get(0).get("inserted")) t.added++;
        else t.updated++;
        db.sql("INSERT INTO match_job (review_id) VALUES (?) ON CONFLICT (review_id) DO UPDATE SET state = 'queued', attempts = 0, run_after = now()")
                .param(saved.get(0).get("id")).update();
    }

    static String problem(JsonNode r) {
        for (String field : List.of("id", "author", "text", "posted", "store")) {
            if (r.path(field).asText("").isBlank()) return "missing " + field;
        }
        JsonNode stars = r.path("stars");
        if (!stars.isInt() || stars.asInt() < 1 || stars.asInt() > 5) return "star rating " + stars.asText() + " is not 1 to 5";
        try {
            LocalDate.parse(r.get("posted").asText());
        } catch (DateTimeParseException e) {
            return "posted date is not a date";
        }
        return null;
    }
}
