package bench;

import bench.Bench.Draft;
import bench.Bench.Report;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.TreeSet;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import java.util.regex.Pattern;
import java.util.stream.Collectors;

/** Asks a model for a repaired listener. What it says counts only after the bench ran it, else fixed rules write the repair. */
class Repair {
    /** by: "model" or "rules". */
    record Answer(String by, String label, Draft draft, List<String> changes, Report report) { }

    private static final int SECONDS = 25;
    private static final Pattern JAVA = Pattern.compile("```java\\s*\\n(.*?)```", Pattern.DOTALL);
    private static final Pattern SQL = Pattern.compile("```sql\\s*\\n(.*?)```", Pattern.DOTALL);
    private static final ObjectMapper JSON = new ObjectMapper();
    private static final String ORDER = """
            You repair a Kafka listener written with Spring. Kafka may deliver a message twice, the process may die after any step, a statement or \
            a send may fail once, and two consumers may work at the same time. Keep the class name, the topics, the text of the outgoing messages \
            and the work in the tables. Use JdbcTemplate (update, queryForObject, queryForList, queryForMap), KafkaTemplate.send with join(), \
            @Transactional, if, loops and try. No other library. Answer with the whole class in one ```java block. If a table is missing, add its \
            CREATE TABLE in one ```sql block.""";

    private final String url;
    private final String key;
    private final String model;
    private final HttpClient http = HttpClient.newBuilder().connectTimeout(Duration.ofSeconds(5)).build();

    Repair(String url, String key, String model) {
        this.url = url.replaceAll("/+$", "");
        this.key = key;
        this.model = model;
    }

    static Repair fromEnvironment() {
        return new Repair(env("LLM_GATEWAY_URL"), env("LLM_API_KEY"), env("LLM_MODEL"));
    }

    private static String env(String name) {
        return System.getenv().getOrDefault(name, "").strip();
    }

    Answer repair(Draft draft) {
        Report before = new Bench(draft).run();
        if (before.ok()) {
            throw new BadInput("There is nothing to repair: the end is right in all " + before.tried() + " stories.");
        }
        if (before.groups().size() == 1) {
            throw new BadInput("The listener already fails on plain delivery. Repair that first, then ask again.");
        }
        String why;
        if (url.isEmpty()) {
            why = "No model is connected, so fixed rules wrote this.";
        } else {
            try {
                Said said = ask(draft, before);
                Report after = new Bench(said.draft()).run();
                if (!sameWork(before, after)) {
                    why = "The model's listener does not do the same work when nothing goes wrong. It was refused, and fixed rules wrote this.";
                } else if (!after.ok()) {
                    why = "The model's listener was refused, it still ends wrong: " + after.headline() + ". Fixed rules wrote this.";
                } else {
                    return new Answer("model", "Written by a model" + (said.name().isEmpty() ? "" : " (" + said.name() + ")")
                            + ". The bench ran it before you saw it.", said.draft(), List.of(), after);
                }
            } catch (BadInput e) {
                why = "The model's listener could not be run: " + e.getMessage() + " Fixed rules wrote this.";
            } catch (IOException e) {
                why = "The model " + e.getMessage() + ", so fixed rules wrote this.";
            }
        }
        return byRules(draft, before, why);
    }

    private static Answer byRules(Draft draft, Report before, String why) {
        Draft now = draft;
        Report report = before;
        List<String> changes = new ArrayList<>();
        for (Rules.Rule rule : Rules.ALL) {
            if (report.ok()) {
                break;
            }
            Rules.Edited e = rule.apply(new Bench(now), now, report);
            if (e == null) {
                continue;
            }
            Report next = new Bench(e.draft()).run();
            if (sameWork(before, next)) {
                now = e.draft();
                report = next;
                changes.addAll(e.changes());
            }
        }
        if (!report.ok()) {
            why += changes.isEmpty() ? " They found nothing to change. " : " It is still not right. ";
            why += report.failed() + " of " + report.tried() + " stories still end wrong, so this one needs a person.";
        }
        return new Answer("rules", why, now, changes, report);
    }

    /** Tables that were empty may fill: a repair needs a place to remember what it has handled. */
    static boolean sameWork(Report before, Report after) {
        var names = before.tables().stream().map(r -> r.substring(0, r.indexOf(':'))).collect(Collectors.toSet());
        var was = before.tables().stream().map(Bench.Compare::plain).sorted().toList();
        var is = after.tables().stream().filter(r -> names.contains(r.substring(0, r.indexOf(':')))).map(Bench.Compare::plain).sorted().toList();
        return after.groups().size() > 1 && was.equals(is) && plain(before.sent()).equals(plain(after.sent()));
    }

    private static TreeSet<String> plain(List<String> sent) {
        return sent.stream().map(Bench.Compare::plain).collect(Collectors.toCollection(TreeSet::new));
    }

    private record Said(Draft draft, String name) { }

    private Said ask(Draft d, Report before) throws IOException {
        String failed = before.groups().stream().filter(g -> g.failed() > 0)
                .map(g -> "- " + g.first().title() + ": " + String.join("; ", g.first().wrong()) + ". " + g.first().cause())
                .collect(Collectors.joining("\n"));
        ObjectNode body = JSON.createObjectNode().put("max_tokens", 1500).put("temperature", 0);
        if (!model.isEmpty()) {
            body.put("model", model);
        }
        var messages = body.putArray("messages");
        messages.addObject().put("role", "system").put("content", ORDER);
        messages.addObject().put("role", "user").put("content", "Listener:\n```java\n" + d.code() + "\n```\nTables:\n```sql\n" + d.schema()
                + "\n```\nMessages:\n" + d.events() + "\nWhat went wrong when it was run:\n" + failed);
        JsonNode said;
        try {
            var request = HttpRequest.newBuilder(URI.create(url + "/v1/chat/completions")).header("Content-Type", "application/json")
                    .timeout(Duration.ofSeconds(SECONDS)).POST(HttpRequest.BodyPublishers.ofString(body.toString()));
            if (!key.isEmpty()) {
                request.header("Authorization", "Bearer " + key);
            }
            var call = http.sendAsync(request.build(), HttpResponse.BodyHandlers.ofString());
            HttpResponse<String> r;
            try {
                r = call.get(SECONDS, TimeUnit.SECONDS);
            } finally {
                call.cancel(true);
            }
            if (r.statusCode() != 200) {
                throw new IOException(r.statusCode() == 429 ? "has no calls left for now" : "answered with error " + r.statusCode());
            }
            said = JSON.readTree(r.body());
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new IOException("did not answer");
        } catch (ExecutionException | TimeoutException | IllegalArgumentException e) {
            throw new IOException("did not answer");
        } catch (com.fasterxml.jackson.core.JsonProcessingException e) {
            throw new IOException("sent something that is not an answer");
        }
        if (said == null || said.path("x_tier").asText().equals("offline")) {
            throw new IOException("is offline");
        }
        String text = said.path("choices").path(0).path("message").path("content").asText("");
        var java = JAVA.matcher(text);
        if (!java.find()) {
            throw new IOException("sent no listener");
        }
        var sql = SQL.matcher(text);
        String more = "";
        if (sql.find()) {
            for (String part : sql.group(1).split(";")) {
                var table = Rules.TABLE.matcher(part);
                if (table.find() && !Pattern.compile("(?i)CREATE\\s+TABLE\\s+" + table.group(1) + "\\b").matcher(d.schema()).find()) {
                    more += "\n" + part.strip() + ";";
                }
            }
        }
        String name = said.path("x_label").asText(said.path("model").asText(""));
        return new Said(new Draft(java.group(1), Rules.closed(d.schema()) + more, d.events(), d.key()), name.length() > 80 ? name.substring(0, 80) : name);
    }
}
