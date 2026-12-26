package bench;

import bench.Delivery.Fault;
import bench.Delivery.Outcome;
import bench.Delivery.Phase;
import bench.Delivery.Step;
import bench.Delivery.Trouble;
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.TreeSet;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;
import java.util.function.Function;
import java.util.stream.Collectors;

/** Runs a listener through the ways a broker can deliver, and compares the end with a run where nothing went wrong. */
class Bench {
    record Draft(String code, String schema, String events, String key) { }

    /** A group of stories. first is the shortest one that ended wrong, or for the plain delivery the run itself. */
    record Group(String id, String name, String about, int tried, int failed, Story first) { }

    record Story(String title, List<String> wrong, List<Step> steps, String cause) { }

    record Report(boolean ok, String headline, int tried, int failed, List<Group> groups, List<String> tables, List<String> sent, String note) { }

    private static final long SECONDS = 20;
    /** More changes between the two consumers than this are not tried. */
    private static final int CHANGES = 2;
    /** One run at a time: the machine is small. A repair gives its place back between runs, and while it waits for a model. */
    private static final Semaphore TURN = new Semaphore(1, true);
    private static final ObjectMapper JSON = new ObjectMapper().enable(DeserializationFeature.USE_BIG_DECIMAL_FOR_FLOATS);

    private final Draft draft;
    final Handler handler;
    final List<Map<String, Object>> events;
    private final List<String> names = new ArrayList<>();
    private long end;

    Bench(Draft draft) {
        this.draft = draft;
        if (draft.code() == null || draft.schema() == null || draft.events() == null || draft.key() == null) {
            throw new BadInput("Something is missing: the listener, the tables, the messages or the key.");
        }
        if (draft.schema().length() > 6000 || draft.events().length() > 6000) {
            throw new BadInput("Tables and messages may hold 6000 characters each.");
        }
        handler = new Handler(draft.code());
        events = read(draft.events());
        String id = idField(events);
        for (int i = 0; i < events.size(); i++) {
            names.add(id == null ? "message " + (i + 1) : Interpreter.text(events.get(i).get(id)));
        }
        if (!events.getFirst().containsKey(draft.key())) {
            throw new BadInput("Messages: no field “" + draft.key() + "” to use as the Kafka key.");
        }
    }

    static List<Map<String, Object>> read(String text) {
        List<Map<String, Object>> list;
        try {
            list = JSON.readValue(text, new TypeReference<>() { });
        } catch (JsonProcessingException e) {
            String where = e.getLocation() == null ? "" : " near line " + e.getLocation().getLineNr();
            throw new BadInput("Messages: write a JSON list of objects" + where + ".");
        }
        if (list == null || list.isEmpty() || list.size() > 4 || list.contains(null)) {
            throw new BadInput("Messages: write one to four messages.");
        }
        List<Map<String, Object>> out = new ArrayList<>();
        for (Map<String, Object> m : list) {
            Map<String, Object> row = new LinkedHashMap<>();
            m.forEach((k, v) -> {
                if (v instanceof Map || v instanceof List) {
                    throw new BadInput("Messages: the field “" + k + "” holds a list or an object. Only plain values are known here.");
                }
                row.put(k, v instanceof Integer i ? (Object) i.longValue() : v);
            });
            out.add(row);
            if (!row.keySet().equals(out.getFirst().keySet()) || row.isEmpty()) {
                throw new BadInput("Messages: all messages need the same fields.");
            }
        }
        return out;
    }

    /** The first field that is different in each message, one with "id" in its name if there is one. */
    static String idField(List<Map<String, Object>> events) {
        List<String> own = events.getFirst().keySet().stream()
                .filter(k -> events.stream().map(e -> String.valueOf(e.get(k))).distinct().count() == events.size()).toList();
        return own.stream().filter(k -> k.toLowerCase().endsWith("id")).findFirst().orElse(own.isEmpty() ? null : own.getFirst());
    }

    Report run() {
        try {
            if (!TURN.tryAcquire(30, TimeUnit.SECONDS)) {
                throw new Busy();
            }
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new Busy();
        }
        try {
            end = System.nanoTime() + SECONDS * 1_000_000_000L;
            return inTurn();
        } finally {
            TURN.release();
        }
    }

    private Report inTurn() {
        ExecutorService pool = Executors.newFixedThreadPool(2, r -> {
            Thread t = new Thread(null, r, "consumer", 512 * 1024);
            t.setDaemon(true);
            return t;
        });
        try (Db db = new Db(draft.schema())) {
            return run(db, pool);
        } finally {
            pool.shutdownNow();
        }
    }

    private Report run(Db db, ExecutorService pool) {
        Function<List<Phase>, Outcome> play = p -> {
            if (System.nanoTime() > end) {
                throw new BadInput("The check took longer than " + SECONDS + " seconds. Use fewer messages or a shorter listener.");
            }
            return new Delivery(handler, db, events, names, pool).play(p);
        };
        List<Phase> all = new ArrayList<>();
        for (int i = 0; i < events.size(); i++) {
            all.add(Phase.of(i));
        }
        Outcome clean = play.apply(all);
        List<Group> groups = new ArrayList<>();
        Tally plain = new Tally("clean", "Each message once", "Nothing goes wrong here. All other stories are compared with this end, so check that it is what you want.");
        if (clean.parked()) {
            plain.add(new Story("Each message arrives once", List.of("The listener fails without any trouble from outside"), clean.steps(),
                    "This is an ordinary bug. The other stories start when plain delivery works."));
            groups.add(plain.group());
            return report(groups, clean);
        }
        plain.tried++;
        plain.first = new Story("Each message arrives once", List.of(), clean.steps(), "");
        groups.add(plain.group());

        Tally again = new Tally("again", "Same message again", "Kafka delivers at least once. After a rebalance or a lost offset commit, a message comes twice.");
        for (int i = 0; i < events.size(); i++) {
            List<Phase> twice = new ArrayList<>(all);
            twice.add(i + 1, Phase.of(i));
            again.judge(names.get(i) + " arrives twice in a row", play.apply(twice), List.of(clean), db);
            List<Phase> later = new ArrayList<>(all);
            later.add(Phase.of(i));
            if (i < events.size() - 1) {
                again.judge(names.get(i) + " comes back after the others", play.apply(later), List.of(clean), db);
            }
        }
        groups.add(again.group());

        groups.add(broken(Trouble.CRASH, clean.effects(), "crash", "Consumer dies",
                "The process stops after any step. Kafka gives the message to the next consumer.", "The consumer dies after step %d of %s", all, clean, play, db));
        groups.add(broken(Trouble.BROKER, clean.sends(), "broker", "Outgoing message not taken",
                "The broker does not answer once. The next try works.", "The broker does not take outgoing message %d of %s", all, clean, play, db));
        groups.add(broken(Trouble.DATABASE, clean.statements(), "database", "Database connection drops",
                "One statement fails once. The next try works.", "The connection drops at statement %d of %s", all, clean, play, db));

        Tally pair = new Tally("pair", "Two messages at the same time", "Different keys mean different partitions, so two consumers work side by side.");
        for (int i = 0; i < events.size(); i++) {
            for (int j = i + 1; j < events.size(); j++) {
                if (String.valueOf(events.get(i).get(draft.key())).equals(String.valueOf(events.get(j).get(draft.key())))) {
                    continue;
                }
                List<Phase> rest = rest(i, j);
                Outcome one = play.apply(before(List.of(Phase.of(i), Phase.of(j)), rest));
                Outcome two = play.apply(before(List.of(Phase.of(j), Phase.of(i)), rest));
                orders(pair, names.get(i) + " and " + names.get(j) + " are handled at the same time", i, j, rest, List.of(one, two), play, db);
            }
        }
        groups.add(pair.group());
        Tally twin = new Tally("twin", "Same message on two consumers", "A slow consumer loses its partition and keeps working while the next one starts.");
        for (int i = 0; i < events.size(); i++) {
            List<Phase> rest = rest(i, i);
            Outcome one = play.apply(before(List.of(Phase.of(i)), rest));
            orders(twin, "Two consumers handle " + names.get(i) + " at the same time", i, i, rest, List.of(one), play, db);
        }
        groups.add(twin.group());
        return report(groups, clean);
    }

    private Group broken(Trouble t, int[] count, String id, String name, String about, String title, List<Phase> all, Outcome clean,
                         Function<List<Phase>, Outcome> play, Db db) {
        Tally tally = new Tally(id, name, about);
        for (int i = 0; i < events.size(); i++) {
            for (int k = 1; k <= count[i]; k++) {
                List<Phase> phases = new ArrayList<>(all);
                phases.set(i, new Phase(i, -1, new Fault(t, k), new boolean[0]));
                tally.judge(title.formatted(k, names.get(i)), play.apply(phases), List.of(clean), db);
            }
        }
        return tally.group();
    }

    private List<Phase> rest(int i, int j) {
        List<Phase> out = new ArrayList<>();
        for (int k = 0; k < events.size(); k++) {
            if (k != i && k != j) {
                out.add(Phase.of(k));
            }
        }
        return out;
    }

    private static List<Phase> before(List<Phase> first, List<Phase> rest) {
        List<Phase> out = new ArrayList<>(first);
        out.addAll(rest);
        return out;
    }

    /** Each order of the steps of two consumers, with at most CHANGES switches, fewest first. */
    private void orders(Tally tally, String title, int a, int b, List<Phase> rest, List<Outcome> right, Function<List<Phase>, Outcome> play, Db db) {
        ArrayDeque<boolean[]> open = new ArrayDeque<>();
        open.add(new boolean[0]);
        while (!open.isEmpty()) {
            boolean[] path = open.poll();
            Outcome o = play.apply(before(List.of(new Phase(a, b, Fault.NONE, path)), rest));
            tally.judge(title, o, right, db);
            int changes = 0;
            for (boolean x : path) {
                changes += x ? 1 : 0;
            }
            for (int at = path.length; changes < CHANGES && at < o.taken().size(); at++) {
                boolean[] next = Arrays.copyOf(path, at + 1);
                next[at] = true;
                open.add(next);
            }
        }
    }

    private Report report(List<Group> groups, Outcome clean) {
        int tried = groups.stream().mapToInt(Group::tried).sum();
        int failed = groups.stream().mapToInt(Group::failed).sum();
        String headline = groups.stream().filter(g -> g.failed() > 0).findFirst()
                .map(g -> g.first().wrong().getFirst()).orElse("The end is right in all " + tried + " stories");
        List<String> tables = new ArrayList<>();
        clean.tables().forEach((t, rows) -> rows.forEach(r -> tables.add(t + ": " + r)));
        return new Report(failed == 0, headline, tried, failed, groups, tables, clean.sent(), handler.note);
    }

    private static final class Tally {
        final String id;
        final String name;
        final String about;
        int tried;
        int failed;
        Story first;

        Tally(String id, String name, String about) {
            this.id = id;
            this.name = name;
            this.about = about;
        }

        void add(Story s) {
            tried++;
            failed++;
            if (first == null || s.steps().size() < first.steps().size()) {
                first = s;
            }
        }

        void judge(String title, Outcome o, List<Outcome> right, Db db) {
            List<String> best = null;
            for (Outcome r : right) {
                List<String> wrong = Compare.differences(r, o, db.keyColumn);
                if (best == null || wrong.size() < best.size()) {
                    best = wrong;
                }
            }
            if (best.isEmpty()) {
                tried++;
            } else {
                add(new Story(title, best, o.steps(), Cause.of(id, o, best)));
            }
        }

        Group group() {
            return new Group(id, name, about, tried, failed, first);
        }
    }

    /** What is different at the end, in words. */
    static final class Compare {
        static String plain(String s) {
            return s.replaceAll("random-\\d+-\\d+-\\d+", "random");
        }

        static List<String> differences(Outcome right, Outcome got, Map<String, String> keys) {
            List<String> out = new ArrayList<>();
            for (String t : right.tables().keySet()) {
                List<String> missing = new ArrayList<>(right.tables().get(t).stream().map(Compare::plain).toList());
                List<String> extra = new ArrayList<>();
                for (String row : got.tables().get(t).stream().map(Compare::plain).toList()) {
                    if (!missing.remove(row)) {
                        extra.add(row);
                    }
                }
                rows(t, missing, extra, keys.get(t), out);
            }
            Map<String, Set<String>> want = byPlain(right.sent());
            Map<String, Set<String>> have = byPlain(got.sent());
            want.keySet().stream().filter(m -> !have.containsKey(m)).forEach(m -> out.add("Never sent: " + m));
            have.forEach((m, copies) -> {
                if (!want.containsKey(m)) {
                    out.add("Sent, but it should not exist: " + m);
                } else if (count(got.sent(), m) < count(right.sent(), m)) {
                    out.add("Never sent: " + m + " (" + count(got.sent(), m) + " of " + count(right.sent(), m) + " went out)");
                } else if (copies.size() > want.get(m).size()) {
                    out.add("Sent " + copies.size() + " times with a new random id each time, so no reader can tell it is the same: " + m);
                }
            });
            if (got.parked()) {
                out.add("A message ends in the dead letter topic");
            }
            return out;
        }

        private static long count(List<String> sent, String message) {
            return sent.stream().filter(m -> plain(m).equals(message)).count();
        }

        private static Map<String, Set<String>> byPlain(List<String> sent) {
            return sent.stream().collect(Collectors.groupingBy(Compare::plain, TreeMap::new, Collectors.toCollection(TreeSet::new)));
        }

        private static void rows(String table, List<String> missing, List<String> extra, String key, List<String> out) {
            for (String row : new ArrayList<>(missing)) {
                String id = key == null ? null : cell(row, key);
                String other = id == null ? null : extra.stream().filter(e -> id.equals(cell(e, key))).findFirst().orElse(null);
                if (other != null) {
                    missing.remove(row);
                    extra.remove(other);
                    List<String> a = List.of(row.split(", "));
                    Set<String> b = new HashSet<>(List.of(other.split(", ")));
                    String should = a.stream().filter(x -> !b.contains(x)).collect(Collectors.joining(", "));
                    b.removeAll(a);
                    out.add(table + " " + id.substring(key.length() + 1) + ": " + String.join(", ", b) + ", should be " + should.replaceFirst("^\\S+ ", ""));
                }
            }
            missing.forEach(r -> out.add("Missing in " + table + ": " + r));
            extra.forEach(r -> out.add("Too much in " + table + ": " + r));
        }

        private static String cell(String row, String key) {
            return Arrays.stream(row.split(", ")).filter(c -> c.startsWith(key + " ")).findFirst().orElse(null);
        }
    }
}
