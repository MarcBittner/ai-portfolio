package demo.flow.app;

import demo.flow.app.Facts.Answer;
import demo.flow.app.Facts.Protocol;
import demo.flow.engine.Engine;
import demo.flow.engine.Records;
import demo.flow.engine.Side;
import demo.flow.x12.X12;
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.EnumMap;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.stream.Stream;

/** What one visitor has chosen and run. Nothing here is shared between visitors. */
public final class Desk {

    /** A choice the page cannot make for the visitor, or a step taken out of turn. */
    public static final class NotNow extends RuntimeException {
        NotNow(String message) {
            super(message);
        }
    }

    private static final List<Long> SIZES = List.of(4 * Facts.KB, 200 * Facts.KB, 2 * Facts.MB, 40 * Facts.MB);
    private static final Map<String, String> NAMES = Map.of(
            "RETAILN", "Retailer North", "RETAILS", "Retailer South", "RETAILW", "Retailer West",
            "CUSTA", "Customer A", "CUSTB", "Customer B", "CUSTC", "Customer C",
            "SUPPLIER", "The supplier", "WAREHOUSE", "The warehouse");

    private final Path dir;
    private final Map<Side, Engine> engines;
    private final Trace trace = new Trace();
    private final Map<Flow, Facts> facts = new EnumMap<>(Flow.class);
    private Flow flow = Flow.ORDERS;
    private Rules.Verdict before;
    private Comparison.Result result;
    private String decision = "";
    private String decidedAt = "";
    private Move move;
    private int runs;

    public Desk(Path dir, Map<Side, Engine> engines) {
        this.dir = dir;
        this.engines = engines;
    }

    private Facts facts(Flow which) {
        return facts.getOrDefault(which, which.facts);
    }

    private boolean keepHabit() {
        return decision.equals("keep");
    }

    public synchronized void select(String id) {
        flow = Flow.of(id);
        clear();
    }

    public synchronized void reset() {
        facts.clear();
        flow = Flow.ORDERS;
        clear();
    }

    private void clear() {
        before = null;
        result = null;
        decision = "";
        move = null;
        trace.clear();
        delete(dir);
    }

    public synchronized void change(String fact, String value) {
        Facts old = facts(flow);
        Facts changed = switch (fact) {
            case "protocol" -> old.with(Protocol.valueOf(value));
            case "answer" -> old.with(Answer.valueOf(value));
            case "size" -> {
                long bytes = Long.parseLong(value);
                if (!SIZES.contains(bytes) && bytes != flow.facts.bytes()) {
                    throw new IllegalArgumentException("That size is not one of the choices.");
                }
                yield old.withBytes(bytes);
            }
            default -> throw new IllegalArgumentException("That fact cannot be changed.");
        };
        before = Rules.decide(old);
        facts.put(flow, changed);
        move = null;
    }

    public synchronized void run() {
        Path state = dir.resolve("run-" + ++runs);
        delete(dir);
        trace.clear();
        move = null;
        Router live = new Router(state, engines, new Switchboard(), trace, keepHabit());
        result = Comparison.run(flow, live, engines, keepHabit());
    }

    public synchronized void decide(String choice) {
        if (!choice.equals("keep") && !choice.equals("correct")) {
            throw new IllegalArgumentException("Choose to keep the habit or to correct it.");
        }
        if (result == null || flow != Flow.ORDERS) {
            throw new NotNow("Run the purchase orders on both platforms first.");
        }
        decision = choice;
        decidedAt = Instant.now().truncatedTo(ChronoUnit.SECONDS).toString();
        // Run again, so that what is shown is what the choice does.
        run();
    }

    /** Why the move button cannot be pressed, or empty when it can. */
    private String blocked() {
        Rules.Verdict verdict = Rules.decide(facts(flow));
        if (verdict.kind() == Rules.Kind.STAY) {
            return "The rules say this flow stays where it is.";
        }
        if (verdict.kind() == Rules.Kind.PERSON) {
            return "Two rules disagree. A person decides before anything moves.";
        }
        if (result == null) {
            return "Run it on both first.";
        }
        if (flow == Flow.ORDERS && decision.isEmpty() && !result.different().isEmpty()) {
            return "Decide about the unit code first: a quantity may never differ unnoticed.";
        }
        return "";
    }

    public synchronized void move() {
        String blocked = blocked();
        if (!blocked.isEmpty()) {
            throw new NotNow(blocked);
        }
        trace.clear();
        move = new Move(dir.resolve("move-" + ++runs), flow);
        move.start();
    }

    public synchronized void repair() {
        if (move == null || move.lanes.held(move.faultyPartner).isEmpty()) {
            throw new NotNow("No message is stopped.");
        }
        move.repair();
    }

    public synchronized void back() {
        if (move == null || !move.repaired || move.back) {
            throw new NotNow("Switch back once the move is complete.");
        }
        move.switchBack();
    }

    public synchronized Map<String, Object> search(String query) {
        List<Trace.Step> steps = trace.search(query);
        Map<String, Object> out = new LinkedHashMap<>();
        out.put("query", query);
        if (steps.isEmpty()) {
            out.put("found", false);
            return out;
        }
        Trace.Step last = steps.get(steps.size() - 1);
        out.put("found", true);
        out.put("now", last.where());
        out.put("who", last.who());
        out.put("steps", steps.stream().map(step -> Map.of("at", step.at().substring(11, 23), "id", step.messageId(),
                "platform", Router.name(step.side()), "what", plain(step.what()))).toList());
        return out;
    }

    private static String plain(String text) {
        for (var entry : NAMES.entrySet()) {
            text = text.replace(entry.getKey(), entry.getValue());
        }
        return text;
    }

    /** The move, partner by partner, with one faulty message and one stop on the way. */
    private final class Move {

        private static final int MESSAGES = 12;
        private static final int FAULTY = 5;
        private static final int CASES = 8;

        private final Path state;
        private final Flow moving;
        private final Switchboard switches = new Switchboard();
        private final List<Inbound> sent = new ArrayList<>();
        private final Map<String, String> notes = new HashMap<>();
        private final List<String> log = new ArrayList<>();
        private Router router;
        private Lanes lanes;
        private Inbound faulty;
        private Inbound original;
        private String faultyPartner;
        private boolean repaired;
        private boolean back;

        Move(Path state, Flow moving) {
            this.state = state;
            this.moving = moving;
            this.router = new Router(state, engines, switches, trace, keepHabit());
            this.lanes = new Lanes(router);
        }

        private Inbound message(int n) {
            String partner = moving.partners.get((n - 1) % moving.partners.size());
            // Numbered from 101, so that no number repeats one from the side-by-side run.
            Inbound message = Samples.message(moving, 100 + n, partner,
                    moving == Flow.ORDERS && n == CASES ? "CA" : "EA");
            if (moving != Flow.DRAWINGS) {
                return message;
            }
            // The file has the size the visitor gave it, which is what made the flow movable.
            Map<String, String> record = Records.parse(message.document());
            record.put("bytes", Long.toString(facts(moving).bytes()));
            return new Inbound(message.messageId(), message.partner(), message.flow(), Records.format(record));
        }

        private Inbound broken(Inbound good) {
            String document = switch (moving) {
                case ORDERS -> miscounted(good.document());
                case PRICE -> without(good.document(), "part number");
                case STOCK -> without(good.document(), "counted at");
                case DRAWINGS -> without(good.document(), "revision");
                default -> without(good.document(), "ship to zip");
            };
            return new Inbound(good.messageId(), good.partner(), good.flow(), document);
        }

        private String miscounted(String order) {
            int count = X12.read(order).interchange().sets().get(0).body().size() + 2;
            return order.replace("SE*" + count + "*", "SE*" + (count - 1) + "*");
        }

        private String without(String record, String field) {
            Map<String, String> fields = Records.parse(record);
            fields.put(field, "");
            return Records.format(fields);
        }

        void start() {
            for (int n = 1; n <= MESSAGES - 1; n++) {
                Inbound message = message(n);
                if (n == FAULTY) {
                    original = message;
                    message = broken(message);
                    faulty = message;
                    faultyPartner = message.partner();
                }
                sent.add(message);
                lanes.offer(message);
                if (n % 3 == 0 && n / 3 <= moving.partners.size()) {
                    String partner = moving.partners.get(n / 3 - 1);
                    switches.set(partner, Side.NEWER);
                    log.add("After message " + n + ", " + NAMES.get(partner) + " was switched to the newer platform."
                            + " Messages already taken in finish where they began.");
                }
            }
            drain();

            Inbound first = sent.get(0);
            router.submit(first);
            notes.put(first.messageId(), "sent twice, delivered once: same answer");
            log.add(NAMES.get(first.partner()) + " sent message 1 again with the same Message-ID."
                    + " It got the same answer and nothing was delivered twice.");
            // With one partner the last message waits its turn behind the stopped one.
            if (moving.partners.size() > 1) {
                stopAndStartAgain();
            }
        }

        private void stopAndStartAgain() {
            Inbound last = message(MESSAGES);
            sent.add(last);
            router.afterDelivery(() -> {
                throw new Stop();
            });
            try {
                router.submit(last);
            } catch (Stop stop) {
                trace.add(last.messageId(), Router.documentNumber(last), router.claim(last),
                        "The router stopped before the receipt went out", "delivered, no receipt", "nobody");
            }
            // A new router knows only what the old one wrote to disk.
            router = new Router(state, engines, switches, trace, keepHabit());
            lanes.resume(router);
            router.submit(last);
            notes.put(last.messageId(), "stopped before the receipt; sent again, delivered once");
            log.add("The router was cut off after delivering message " + MESSAGES + " and before its receipt."
                    + " A new router read the journal from disk; the message was sent again: still one delivery.");
        }

        private void drain() {
            for (String partner : moving.partners) {
                while (lanes.step(partner)) {
                    // until the queue is empty or held
                }
            }
        }

        void repair() {
            Inbound corrected = new Inbound(original.messageId() + "-corrected", original.partner(), original.flow(),
                    original.document());
            lanes.repair(faultyPartner, corrected);
            sent.set(sent.indexOf(faulty), corrected);
            notes.put(corrected.messageId(), "corrected and sent again under a new Message-ID");
            drain();
            repaired = true;
            log.add("The corrected message arrived once, and the messages waiting behind it followed in order.");
            if (moving.partners.size() == 1) {
                stopAndStartAgain();
            }
        }

        void switchBack() {
            moving.partners.forEach(partner -> switches.set(partner, Side.OLDER));
            log.add("All partners were switched back to the older platform; three more messages were taken in.");
            for (int n = MESSAGES + 1; n <= MESSAGES + 3; n++) {
                Inbound message = message(n);
                sent.add(message);
                lanes.offer(message);
            }
            drain();
            back = true;
        }

        Map<String, Object> view() {
            Map<String, Router.Delivery> delivered = new HashMap<>();
            router.deliveries().forEach(d -> delivered.put(d.messageId(), d));
            Map<String, Object> out = new LinkedHashMap<>();
            Map<String, Object> held = null;
            List<Map<String, Object>> rows = new ArrayList<>();
            Map<String, Long> last = new HashMap<>();
            boolean ordered = true;
            for (Router.Delivery delivery : router.deliveries()) {
                long number = Long.parseLong(delivery.documentNumber().replaceAll("\\D", ""));
                ordered &= number > last.getOrDefault(delivery.partner(), 0L);
                last.put(delivery.partner(), number);
            }
            for (int i = 0; i < sent.size(); i++) {
                Inbound message = sent.get(i);
                Router.Delivery delivery = delivered.get(message.messageId());
                Side side = router.claim(message);
                String status;
                if (delivery != null) {
                    status = "delivered";
                } else if (!repaired && message.messageId().equals(faulty.messageId())) {
                    status = "stopped";
                } else {
                    status = "waiting behind the stopped one";
                }
                Map<String, Object> row = new LinkedHashMap<>();
                row.put("n", i + 1);
                row.put("partner", NAMES.get(message.partner()));
                row.put("number", Router.documentNumber(message));
                row.put("platform", Router.name(side));
                row.put("status", status);
                row.put("note", notes.getOrDefault(message.messageId(), ""));
                if (delivery != null && moving == Flow.ORDERS) {
                    Map<String, String> fields = Records.parse(delivery.output());
                    row.put("quantity", fields.get("line 1 quantity") + " " + fields.get("line 1 unit"));
                }
                rows.add(row);
            }
            lanes.held(faultyPartner).ifPresent(stopped -> out.put("held", heldView(stopped)));
            long distinct = router.deliveries().stream().map(Router.Delivery::documentNumber).distinct().count();
            out.put("rows", rows);
            out.put("log", log);
            out.put("partners", moving.partners.stream().map(partner -> Map.of("name", NAMES.get(partner),
                    "platform", Router.name(switches.sideFor(partner)))).toList());
            out.put("sent", sent.size());
            out.put("delivered", distinct);
            out.put("doubled", router.deliveries().size() - distinct);
            out.put("missing", sent.size() - distinct);
            out.put("ordered", ordered);
            out.put("repaired", repaired);
            out.put("back", back);
            return out;
        }

        private Map<String, Object> heldView(Lanes.Held stopped) {
            String text = stopped.reply().text();
            boolean ours = moving != Flow.ORDERS && moving != Flow.PRICE;
            String why = moving == Flow.ORDERS
                    ? "The end of the order (SE) counts one segment fewer than arrived, so the file cannot be trusted."
                    : text.replace("Stopped: ", "").replace("ship to zip", "ship-to ZIP code").replace("counted at", "time of the count");
            Map<String, Object> out = new LinkedHashMap<>();
            out.put("partner", NAMES.get(stopped.message().partner()));
            out.put("number", Router.documentNumber(stopped.message()));
            out.put("why", why);
            out.put("who", ours ? "Your team: your own record is incomplete." : "The partner: they send it again.");
            if (moving == Flow.ORDERS) {
                out.put("answer", text.lines().filter(line -> line.startsWith("AK5") || line.startsWith("AK9"))
                        .collect(java.util.stream.Collectors.joining(" ")));
            }
            return out;
        }
    }

    /** Stands for the process dying between two steps. */
    private static final class Stop extends RuntimeException {
    }

    public synchronized Map<String, Object> view() {
        Facts now = facts(flow);
        Rules.Verdict verdict = Rules.decide(now);
        Map<String, Object> out = new LinkedHashMap<>();
        out.put("flows", Stream.of(Flow.values()).map(f -> Map.of("id", f.id, "title", f.title)).toList());
        out.put("flow", flow.id);
        out.put("title", flow.title);

        Map<String, Object> shown = new LinkedHashMap<>();
        shown.put("format", now.format().label);
        shown.put("partner", flow.other);
        shown.put("protocol", now.protocol().name());
        shown.put("answer", now.answer().name());
        shown.put("size", Long.toString(now.bytes()));
        shown.put("change", now.change().label);
        out.put("facts", shown);
        Map<String, Object> options = new LinkedHashMap<>();
        options.put("protocol", Stream.of(Protocol.values()).map(p -> option(p.name(), p.label)).toList());
        options.put("answer", Stream.of(Answer.values()).map(a -> option(a.name(), a.label)).toList());
        options.put("size", Stream.concat(SIZES.stream(), Stream.of(flow.facts.bytes())).distinct().sorted()
                .map(bytes -> option(Long.toString(bytes), flow.facts.withBytes(bytes).size())).toList());
        out.put("options", options);

        Map<String, Object> answer = new LinkedHashMap<>();
        answer.put("kind", verdict.kind().name());
        answer.put("sentence", verdict.sentence());
        answer.put("rules", verdict.rules().stream().map(rule -> ruleView(rule, now)).toList());
        if (before != null && !before.ids().equals(verdict.ids())) {
            List<String> added = verdict.ids().stream().filter(id -> !before.ids().contains(id)).toList();
            List<String> gone = before.ids().stream().filter(id -> !verdict.ids().contains(id)).toList();
            String text = (added.isEmpty() ? "" : rules(added) + (added.size() == 1 ? " now applies. "
                    : " now apply. ")) + (gone.isEmpty() ? "" : rules(gone)
                    + (gone.size() == 1 ? " no longer does. " : " no longer do. "));
            answer.put("changed", text + (before.kind() == verdict.kind() ? "The answer stays the same."
                    : "Before your change: " + before.sentence() + "."));
        }
        out.put("verdict", answer);

        if (result != null) {
            Map<String, Object> run = new LinkedHashMap<>();
            run.put("messages", result.messages());
            run.put("same", result.same());
            run.put("ignored", result.ignored());
            run.put("acknowledgments", result.acknowledgments());
            run.put("different", result.different().stream().map(d -> Map.of("number", d.documentNumber(),
                    "partner", NAMES.get(d.partner()), "fields", d.fields())).toList());
            out.put("run", run);
        }
        if (!decision.isEmpty()) {
            out.put("decision", Map.of("choice", decision, "at", decidedAt, "text", decision.equals("keep")
                    ? "Keep the habit: the newer platform also sends CA (case) on as EA (each), quantity unchanged."
                    : "Correct it: from the switch on, cases arrive as cases (CA), not as single pieces (EA)."));
        }
        out.put("blocked", blocked());
        if (move != null) {
            out.put("move", move.view());
        }
        out.put("roadmap", roadmap());
        out.put("allRules", Rules.TABLE.stream().map(rule -> Map.of("id", rule.id(), "sentence", rule.sentence(),
                "vote", rule.vote() == Rules.Kind.MOVE ? "move" : "stay")).toList());
        return out;
    }

    private static String rules(List<String> ids) {
        return (ids.size() == 1 ? "Rule " : "Rules ") + String.join(" and ", ids);
    }

    private static Map<String, String> option(String value, String label) {
        return Map.of("value", value, "label", label);
    }

    private static Map<String, String> ruleView(Rules.Rule rule, Facts facts) {
        return Map.of("id", rule.id(), "sentence", rule.sentence(), "read", rule.read().apply(facts),
                "vote", rule.vote() == Rules.Kind.MOVE ? "move" : "stay");
    }

    /** The same rules over all six flows: what moves, what stays, what waits, what needs a person. */
    private List<Map<String, Object>> roadmap() {
        Map<String, List<String>> groups = new LinkedHashMap<>();
        for (String group : List.of("Move next", "Wait for the file transfer move", "Stay", "A person decides first")) {
            groups.put(group, new ArrayList<>());
        }
        Stream.of(Flow.values()).sorted(Comparator.comparingInt(Enum::ordinal)).forEach(f -> {
            Rules.Verdict verdict = Rules.decide(facts(f));
            String group = switch (verdict.kind()) {
                case MOVE -> "Move next";
                case PERSON -> "A person decides first";
                case STAY -> verdict.ids().contains("F") ? "Wait for the file transfer move" : "Stay";
            };
            String why = verdict.ids().isEmpty() ? "no rule asks for a move"
                    : (verdict.ids().size() == 1 ? "rule " : "rules ") + String.join(", ", verdict.ids());
            groups.get(group).add(f.title + " (" + why + ")");
        });
        return groups.entrySet().stream().filter(e -> !e.getValue().isEmpty())
                .map(e -> Map.<String, Object>of("group", e.getKey(), "flows", e.getValue())).toList();
    }

    static void delete(Path dir) {
        if (!Files.exists(dir)) {
            return;
        }
        try (Stream<Path> paths = Files.walk(dir)) {
            paths.sorted(Comparator.reverseOrder()).forEach(path -> path.toFile().delete());
        } catch (IOException error) {
            throw new UncheckedIOException(error);
        }
    }
}
