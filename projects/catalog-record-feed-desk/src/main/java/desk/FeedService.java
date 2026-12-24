package desk;

import java.time.LocalTime;
import java.time.ZoneOffset;
import java.time.format.DateTimeFormatter;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import org.springframework.boot.context.event.ApplicationReadyEvent;
import org.springframework.context.event.EventListener;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.ObjectMapper;

@Service
public class FeedService {
    static final int MAX_EVENTS = 300;

    public record Result(int indexed, int skippedOlder, List<Map<String, Object>> stillParked) {}

    private record Parked(long id, String sentAt, String recordId, String payload) {}

    private final JdbcClient db;
    private final ObjectMapper json;

    FeedService(JdbcClient db, ObjectMapper json) {
        this.db = db;
        this.json = json;
    }

    @EventListener(ApplicationReadyEvent.class)
    @Transactional
    public void seedIfEmpty() {
        if (count("select count(*) from event") == 0) {
            reset();
        }
    }

    @Transactional
    public void reset() {
        lock();
        db.sql("truncate event, record, rule, contract_check, timeline restart identity").update();
        for (Seed.Message m : Seed.normalDay()) {
            accept(m.sentAt(), m.payload());
        }
        note("14:05", "Cataloging system releases version 5.0. The search service is not told.");
        for (Seed.Message m : Seed.afterRelease()) {
            accept(m.sentAt(), m.payload());
        }
        db.sql("insert into contract_check(name, payload) values ('Cataloging 4.x record', ?)")
                .param(Seed.normalDay().get(0).payload()).update();
    }

    @Transactional
    public Map<String, Object> ingest(String payload) {
        lock();
        if (count("select count(*) from event") >= MAX_EVENTS) {
            throw new IllegalStateException("The demo's message log is full. Press Reset demo.");
        }
        return accept(LocalTime.now(ZoneOffset.UTC).format(DateTimeFormatter.ofPattern("HH:mm")), payload);
    }

    private Map<String, Object> accept(String sentAt, String payload) {
        JsonNode node = json.readTree(payload);
        Contract.Verdict verdict = Contract.read(node, activeRules());
        String recordId = node.path("recordId").asString("unknown");
        String status = !verdict.ok() ? "parked" : index(verdict.entry()) ? "indexed" : "superseded";
        db.sql("insert into event(sent_at, record_id, payload, status, problems) values (?,?,?,?,?)")
                .params(sentAt, recordId, payload, status, String.join("; ", verdict.problems())).update();
        return Map.of("recordId", recordId, "status", status, "problems", verdict.problems());
    }

    /** False when search already holds this revision or a newer one. */
    private boolean index(Contract.Entry e) {
        return db.sql("""
                insert into record(record_id, revision, title, contributor, issued, format, subjects, collection)
                values (?,?,?,?,?,?,?,?)
                on conflict (record_id) do update set revision = excluded.revision, title = excluded.title,
                  contributor = excluded.contributor, issued = excluded.issued, format = excluded.format,
                  subjects = excluded.subjects, collection = excluded.collection
                where record.revision < excluded.revision""")
                .params(e.recordId(), e.revision(), e.title(), e.contributor(), e.issued(), e.format(),
                        String.join(", ", e.subjects()), e.collection())
                .update() == 1;
    }

    public List<Map<String, Object>> search(String q) {
        String text = q == null ? "" : q.strip();
        if (text.isEmpty()) {
            return db.sql("select * from record order by record_id").query().listOfRows();
        }
        return db.sql("""
                select * from record
                where to_tsvector('english', title || ' ' || contributor || ' ' || subjects)
                      @@ websearch_to_tsquery('english', ?)
                order by record_id""").param(text).query().listOfRows();
    }

    public Map<String, Object> status() {
        Map<String, Object> out = new LinkedHashMap<>();
        out.put("searchable", count("select count(*) from record"));
        out.put("parked", count("select count(*) from event where status = 'parked'"));
        out.put("replayed", count("select count(*) from event where status = 'replayed'"));
        out.put("activeRules", activeRules().stream().sorted().toList());
        out.put("timeline", db.sql("select at, what from timeline order by id").query().listOfRows());
        return out;
    }

    public List<Map<String, Object>> parkedByCause() {
        Map<String, List<Parked>> groups = new LinkedHashMap<>();
        Set<String> rules = activeRules();
        for (Parked p : parked()) {
            String cause = String.join("; ", Contract.read(json.readTree(p.payload()), rules).problems());
            if (cause.isEmpty()) {
                cause = "Passes the current rules, waiting for replay";
            }
            groups.computeIfAbsent(cause, k -> new ArrayList<>()).add(p);
        }
        return groups.entrySet().stream().map(g -> Map.<String, Object>of(
                "cause", g.getKey(),
                "count", g.getValue().size(),
                "firstSent", g.getValue().get(0).sentAt(),
                "recordIds", g.getValue().stream().map(Parked::recordId).toList(),
                "sample", g.getValue().get(0).payload())).toList();
    }

    @Transactional
    public Result replay(Set<String> chosen, boolean apply) {
        if (!Contract.RULES.containsAll(chosen)) {
            throw new IllegalArgumentException("Unknown rule. Known rules: " + Contract.RULES);
        }
        lock();
        Set<String> rules = new HashSet<>(activeRules());
        rules.addAll(chosen);
        int indexed = 0;
        int older = 0;
        List<Map<String, Object>> still = new ArrayList<>();
        Map<String, Integer> seen = new LinkedHashMap<>();
        for (Parked p : parked()) {
            Contract.Verdict v = Contract.read(json.readTree(p.payload()), rules);
            if (!v.ok()) {
                still.add(Map.of("recordId", p.recordId(), "problems", v.problems()));
                continue;
            }
            Integer held = seen.containsKey(p.recordId()) ? seen.get(p.recordId())
                    : db.sql("select revision from record where record_id = ?").param(p.recordId())
                            .query(Integer.class).optional().orElse(0);
            boolean newer = v.entry().revision() > held;
            seen.put(p.recordId(), Math.max(held, v.entry().revision()));
            if (newer) {
                indexed++;
            } else {
                older++;
            }
            if (apply) {
                if (newer) {
                    index(v.entry());
                }
                db.sql("update event set status = ? where id = ?")
                        .params(newer ? "replayed" : "superseded", p.id()).update();
            }
        }
        if (apply) {
            for (String rule : chosen) {
                db.sql("insert into rule(name) values (?) on conflict do nothing").param(rule).update();
            }
            note("You", "Reading rules applied and parked messages replayed: " + indexed + " indexed, " + older
                    + " skipped as older, " + still.size() + " still parked.");
        }
        return new Result(indexed, older, still);
    }

    @Transactional
    public void saveCheck(String recordId) {
        String payload = db.sql("""
                select payload from event where record_id = ? and status in ('parked', 'replayed', 'superseded')
                order by id limit 1""").param(recordId).query(String.class).optional()
                .orElseThrow(() -> new IllegalArgumentException("No parked or replayed message for " + recordId));
        int added = db.sql("insert into contract_check(name, payload) values (?, ?) on conflict (name) do nothing")
                .params("Sample from " + recordId, payload).update();
        if (added == 1) {
            note("You", "Message for " + recordId + " saved as a contract check.");
        }
    }

    public List<Map<String, Object>> checks() {
        Set<String> rules = activeRules();
        return db.sql("select name, payload from contract_check order by id").query().listOfRows().stream()
                .map(row -> {
                    var problems = Contract.read(json.readTree((String) row.get("payload")), rules).problems();
                    return Map.<String, Object>of("name", row.get("name"), "passes", problems.isEmpty(),
                            "problems", problems);
                }).toList();
    }

    public Map<String, Object> review() {
        long parked = count("select count(*) from event where status = 'parked'");
        long replayed = count("select count(*) from event where status = 'replayed'");
        long older = count("select count(*) from event where status = 'superseded'");
        long checks = count("select count(*) from contract_check");
        Set<String> rules = activeRules();
        List<String> open = parkedByCause().stream()
                .map(g -> String.join(", ", strings(g.get("recordIds"))) + ": " + g.get("cause")).toList();
        List<String> actions = new ArrayList<>();
        actions.add(rules.equals(Contract.RULES) ? "Done: the search service reads both record shapes."
                : "To do: read both record shapes, then replay the parked messages.");
        actions.add(checks > 1 ? "Done: a version 5.0 sample is now one of the contract checks."
                : "To do: save a version 5.0 sample as a contract check.");
        actions.add("To do: ask the cataloging team to publish field changes as a new contract version before release.");
        actions.add("To do: alert the on-call engineer on the first parked message, not when a reader notices.");
        actions.add("Teach: walk the team through this replay, and why an older revision never overwrites a newer one.");
        return Map.of(
                "happened", "Version 5.0 of the cataloging system renamed issued to dateIssued and turned each "
                        + "subject into an object. The search service parked those messages, so readers saw old "
                        + "titles and could not find new records.",
                "now", replayed + " replayed into search, " + older + " skipped as older than what search holds, "
                        + parked + " still parked.",
                "stillOpen", open,
                "actions", actions);
    }

    private static List<String> strings(Object list) {
        return ((List<?>) list).stream().map(String::valueOf).toList();
    }

    private List<Parked> parked() {
        return db.sql("select id, sent_at, record_id, payload from event where status = 'parked' order by id")
                .query((rs, n) -> new Parked(rs.getLong(1), rs.getString(2), rs.getString(3), rs.getString(4)))
                .list();
    }

    private Set<String> activeRules() {
        return new HashSet<>(db.sql("select name from rule").query(String.class).list());
    }

    private long count(String sql) {
        return db.sql(sql).query(Long.class).single();
    }

    private void note(String at, String what) {
        db.sql("insert into timeline(at, what) values (?, ?)").params(at, what).update();
    }


    // Visitors share one database; writers take turns until commit.
    private void lock() {
        db.sql("select pg_advisory_xact_lock(1)").query((rs, n) -> 0).single();
    }
}
