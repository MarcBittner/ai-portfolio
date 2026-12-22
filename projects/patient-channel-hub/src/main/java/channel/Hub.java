package channel;

import com.fasterxml.jackson.databind.JsonNode;
import java.time.Clock;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Service;

/** All state is in memory; every mutation is synchronized so concurrent redelivery cannot double-apply. */
@Service
public class Hub {
    static final int MAX_ENTRIES = 50;
    private static final int MAX_ITEMS = 300;
    private static final int MAX_LOG = 100;
    private static final Set<String> TYPES = Set.of("Appointment", "DiagnosticReport", "Invoice", "Communication");

    public record Person(String id, String name, String birthDate) {}
    public record Item(String source, String type, String id, int version, String localPatient,
                       String when, String title, String status) {}
    public record Outcome(String resource, String result, String detail) {}
    public record Held(String source, String localPatient, String name, String birthDate, int waiting) {}
    public record Writeback(String key, String source, String appointment, String state, int attempts,
                            Instant nextAttempt) {}
    public record Audit(Instant at, String actor, String action, String result) {}

    private final Clock clock = Clock.systemUTC();
    private final Map<String, Person> people = new LinkedHashMap<>();
    private final Map<String, String> links = new LinkedHashMap<>();
    private final Map<String, JsonNode> sourcePatients = new LinkedHashMap<>();
    private final Map<String, Item> items = new LinkedHashMap<>();
    private final Map<String, Writeback> outbox = new LinkedHashMap<>();
    private final Map<String, Integer> emrReceived = new LinkedHashMap<>();
    private final Set<String> offline = new java.util.HashSet<>();
    private final List<Audit> audit = new ArrayList<>();

    public Hub() {
        reset();
    }

    public synchronized void reset() {
        people.clear();
        links.clear();
        sourcePatients.clear();
        items.clear();
        outbox.clear();
        emrReceived.clear();
        offline.clear();
        audit.clear();
        people.put("p-100", new Person("p-100", "Dana Reyes", "1984-03-12"));
        people.put("p-200", new Person("p-200", "Sam Okafor", "1971-11-02"));
        links.put("lakeside/LK-4471", "p-100");
        links.put("lakeside/LK-8812", "p-200");
        links.put("hillcrest/HC-9920", "p-100");
    }

    public synchronized List<Outcome> ingest(String source, JsonNode bundle) {
        JsonNode entries = bundle.path("entry");
        if (!"Bundle".equals(bundle.path("resourceType").asText()) || !entries.isArray()) {
            throw new IllegalArgumentException("Expected a FHIR Bundle with an entry array");
        }
        if (entries.size() > MAX_ENTRIES) {
            throw new IllegalArgumentException("A bundle may hold at most " + MAX_ENTRIES + " entries");
        }
        List<Outcome> out = new ArrayList<>();
        for (JsonNode entry : entries) {
            out.add(apply(source, entry.path("resource")));
        }
        return out;
    }

    private Outcome apply(String source, JsonNode r) {
        String type = clip(r.path("resourceType").asText());
        String id = clip(r.path("id").asText());
        String ref = type + "/" + id;
        if (id.isEmpty()) {
            return new Outcome(ref, "rejected", "no id");
        }
        if (type.equals("Patient")) {
            if (sourcePatients.size() < MAX_ITEMS) {
                sourcePatients.put(source + "/" + id, r);
            }
            return new Outcome(ref, "noted", "demographics kept for identity checks");
        }
        if (!TYPES.contains(type)) {
            return new Outcome(ref, "rejected", "resource type is not part of the patient channel");
        }
        String local = patientRef(r);
        if (local.isEmpty()) {
            return new Outcome(ref, "rejected", "no Patient reference");
        }
        int version = r.path("meta").path("versionId").asInt(1);
        String key = source + "/" + ref;
        Item have = items.get(key);
        if (have != null && have.version() == version) {
            return new Outcome(ref, "duplicate", "version " + version + " already applied");
        }
        if (have != null && have.version() > version) {
            return new Outcome(ref, "stale", "version " + version + " arrived after " + have.version());
        }
        if (have == null && items.size() >= MAX_ITEMS) {
            return new Outcome(ref, "rejected", "demo store is full, press Reset demo");
        }
        items.put(key, new Item(source, type, id, version, local, when(r, type), title(r, type),
                clip(r.path("status").asText())));
        if (!links.containsKey(source + "/" + local)) {
            return new Outcome(ref, "held", "patient " + local + " is not linked to a person");
        }
        return new Outcome(ref, have == null ? "added" : "updated", "version " + version);
    }

    private static String patientRef(JsonNode r) {
        String direct = r.path("subject").path("reference").asText();
        if (direct.startsWith("Patient/")) {
            return clip(direct.substring(8));
        }
        for (JsonNode p : r.path("participant")) {
            String ref = p.path("actor").path("reference").asText();
            if (ref.startsWith("Patient/")) {
                return clip(ref.substring(8));
            }
        }
        return "";
    }

    private static String when(JsonNode r, String type) {
        return clip(r.path(switch (type) {
            case "Appointment" -> "start";
            case "DiagnosticReport" -> "effectiveDateTime";
            case "Invoice" -> "date";
            default -> "sent";
        }).asText());
    }

    private static String title(JsonNode r, String type) {
        return clip(switch (type) {
            case "Appointment" -> r.path("description").asText();
            case "DiagnosticReport" -> r.path("code").path("text").asText();
            case "Invoice" -> "Bill: $" + r.path("totalGross").path("value").decimalValue().setScale(2, java.math.RoundingMode.HALF_UP);
            default -> r.path("payload").path(0).path("contentString").asText();
        });
    }

    private static String clip(String s) {
        return s.length() > 160 ? s.substring(0, 160) : s;
    }

    public synchronized List<Item> timeline(String personId) {
        return items.values().stream()
                .filter(i -> personId.equals(links.get(i.source() + "/" + i.localPatient())))
                .sorted(Comparator.comparing(Item::when).reversed())
                .toList();
    }

    public synchronized List<Held> held() {
        Map<String, Integer> waiting = new LinkedHashMap<>();
        for (Item i : items.values()) {
            String k = i.source() + "/" + i.localPatient();
            if (!links.containsKey(k)) {
                waiting.merge(k, 1, Integer::sum);
            }
        }
        return waiting.entrySet().stream().map(e -> {
            String[] k = e.getKey().split("/", 2);
            JsonNode p = sourcePatients.get(e.getKey());
            String name = p == null ? "unknown" : p.path("name").path(0).path("text").asText("unknown");
            String dob = p == null ? "unknown" : p.path("birthDate").asText("unknown");
            return new Held(k[0], k[1], clip(name), clip(dob), e.getValue());
        }).toList();
    }

    /** Name alone never links a record: the birth date on the source Patient resource must match too. */
    public synchronized void link(String source, String local, String personId) {
        Person person = people.get(personId);
        JsonNode p = sourcePatients.get(source + "/" + local);
        if (person == null || p == null) {
            throw new IllegalArgumentException("Unknown person or source patient");
        }
        if (!person.birthDate().equals(p.path("birthDate").asText())) {
            throw new IllegalStateException("Link refused: birth date " + p.path("birthDate").asText()
                    + " does not match " + person.birthDate() + " for " + person.name());
        }
        links.put(source + "/" + local, personId);
    }

    public synchronized Writeback confirm(String personId, String source, String appointmentId) {
        Item item = items.get(source + "/Appointment/" + appointmentId);
        if (item == null || !personId.equals(links.get(source + "/" + item.localPatient()))) {
            throw new IllegalArgumentException("No such appointment for this patient");
        }
        String key = "confirm:" + source + ":" + appointmentId;
        outbox.putIfAbsent(key, new Writeback(key, source, appointmentId, "queued", 0, clock.instant()));
        deliver(false);
        return outbox.get(key);
    }

    @Scheduled(fixedDelay = 2000)
    public synchronized void drain() {
        deliver(false);
    }

    public synchronized void deliver(boolean now) {
        Instant t = clock.instant();
        for (Writeback w : List.copyOf(outbox.values())) {
            if (w.state().equals("delivered") || (!now && w.nextAttempt().isAfter(t))) {
                continue;
            }
            int n = w.attempts() + 1;
            if (offline.contains(w.source())) {
                Instant next = t.plusSeconds(Math.min(16, 1L << Math.min(n, 4)));
                outbox.put(w.key(), new Writeback(w.key(), w.source(), w.appointment(), "retrying", n, next));
            } else {
                emrReceived.merge(w.key(), 1, Integer::sum);
                outbox.put(w.key(), new Writeback(w.key(), w.source(), w.appointment(), "delivered", n, t));
            }
        }
    }

    public synchronized void setOnline(String source, boolean online) {
        if (online) {
            offline.remove(source);
            deliver(true);
        } else {
            offline.add(source);
        }
    }

    public synchronized List<Writeback> outbox() {
        return List.copyOf(outbox.values());
    }

    public synchronized Map<String, Integer> emrReceived() {
        return new LinkedHashMap<>(emrReceived);
    }

    public synchronized Set<String> offline() {
        return Set.copyOf(offline);
    }

    public synchronized Person person(String id) {
        return people.get(id);
    }

    public synchronized void record(String actor, String action, String result) {
        audit.add(0, new Audit(clock.instant(), clip(actor), clip(action), result));
        while (audit.size() > MAX_LOG) {
            audit.remove(audit.size() - 1);
        }
    }

    public synchronized List<Audit> audit() {
        return List.copyOf(audit);
    }
}
