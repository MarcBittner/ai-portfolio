package mergecheck;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.TreeMap;
import java.util.TreeSet;

/** Runs a handler through each kind of trouble a consumer meets, and compares the end with a run without trouble. */
public final class Bench {
    public record Input(String source, String schema, String events) {
    }

    /** One place where the end is not what a run without trouble leaves. */
    public record Difference(String kind, String what, String got, String expected) {
        String text() {
            return switch (kind) {
                case "missing row" -> "No row for " + what;
                case "extra row" -> "A row too many: " + what;
                case "lost message" -> "Message never sent: " + what;
                case "wrong message" -> "Message sent that is not true: " + what;
                default -> what + " is " + got + ", should be " + expected;
            };
        }
    }

    public record Row(String id, String name, int tried, int wrong, String example, String trial) {
    }

    public record Report(boolean merge, int tried, int wrong, List<Row> rows, List<String> notes, List<Long> notRun) {
    }

    public record Shown(String consumer, String event, int attempt, long line, String what, String result, String mark, List<String> saved) {
    }

    public record Replay(String trial, String name, String how, List<Shown> steps, List<Difference> differences, List<String> says) {
    }

    record Plan(String row, String id) {
    }

    private record End(World.State state, boolean twice, boolean neverAcknowledged) {
    }

    static final Map<String, String> ROWS = new LinkedHashMap<>();

    static {
        ROWS.put("plain", "Nothing goes wrong");
        ROWS.put("again", "The same event arrives again");
        ROWS.put("die", "The process dies halfway");
        ROWS.put("db", "The database fails once");
        ROWS.put("broker", "The broker refuses a message once");
        ROWS.put("pair", "Two events at the same moment");
        ROWS.put("same", "Two consumers hold the same event");
    }

    static final int MAX_TRIALS = 420;
    private static final long MAX_NANOS = 12_000_000_000L;

    private final Source src;
    private final List<String> schema;
    private final List<Map<String, String>> events;
    private final Set<String> compared;
    private final Map<String, World.State> expected = new LinkedHashMap<>();
    private final Set<Long> lines = new TreeSet<>();
    private final long start = System.nanoTime();

    /** compared: the tables that count, or null for all of them. A repair may bring tables of its own. */
    Bench(Input in, Set<String> compared) {
        src = new Source(in.source);
        schema = Sql.schema(in.schema);
        events = Events.read(in.events);
        this.compared = compared;
    }

    public Bench(Input in) {
        this(in, null);
    }

    Source source() {
        return src;
    }

    Set<String> tables() {
        return expected(order()).tables().keySet();
    }

    private List<Integer> order() {
        var o = new ArrayList<Integer>();
        for (int i = 0; i < events.size(); i++) o.add(i);
        return o;
    }

    private World.State expected(List<Integer> order) {
        String key = order.toString();
        World.State known = expected.get(key);
        if (known != null) return known;
        try (var t = new Trial(src, schema, lines, false)) {
            for (int e : order) {
                t.serve("A", events.get(e), 1, -1, Trial.Trouble.NONE);
                if (t.givenUp) throw new Unsupported("The handler fails without any trouble. Event " + Events.key(events.get(e)) + ": " + t.steps.get(t.steps.size() - 1).what() + ".");
            }
            World.State s = only(t.world.state());
            expected.put(key, s);
            return s;
        }
    }

    private World.State only(World.State s) {
        if (compared == null) return s;
        var kept = new LinkedHashMap<>(s.tables());
        kept.keySet().retainAll(compared);
        return new World.State(kept, s.sent());
    }

    /** The ends that would be right for each order of the events. A repair must leave the same ones. */
    Map<String, World.State> ends() {
        var out = new TreeMap<String, World.State>();
        for (List<Integer> o : orders(List.of(), order())) {
            World.State s = expected(o);
            out.put(o.toString(), new World.State(s.tables(), new ArrayList<>(sorted(s))));
        }
        return out;
    }

    private static Set<World.Message> sorted(World.State s) {
        var t = new TreeSet<World.Message>((a, b) -> a.toString().compareTo(b.toString()));
        t.addAll(s.sent());
        return t;
    }

    private static List<List<Integer>> orders(List<Integer> head, List<Integer> rest) {
        if (rest.isEmpty()) return List.of(head);
        var out = new ArrayList<List<Integer>>();
        for (Integer x : rest) {
            var h = new ArrayList<>(head);
            h.add(x);
            var r = new ArrayList<>(rest);
            r.remove(x);
            out.addAll(orders(h, r));
        }
        return out;
    }

    private List<Plan> plans(List<List<Trial.Kind>> kinds, List<String> notes) {
        var out = new ArrayList<Plan>();
        out.add(new Plan("plain", "plain"));
        for (int e = 0; e < events.size(); e++) {
            out.add(new Plan("again", "again:" + e));
            if (e < events.size() - 1) out.add(new Plan("again", "late:" + e));
        }
        for (int e = 0; e < events.size(); e++) for (int k = 0; k < kinds.get(e).size(); k++) {
            out.add(new Plan("die", "die:" + e + ":" + k));
            Trial.Kind kind = kinds.get(e).get(k);
            if (kind == Trial.Kind.DB || kind == Trial.Kind.COMMIT) out.add(new Plan("db", "db:" + e + ":" + k));
            // After a failed statement PostgreSQL gives up the whole transaction, MySQL goes on with it.
            if (kind == Trial.Kind.DB) out.add(new Plan("db", "alone:" + e + ":" + k));
            if (kind == Trial.Kind.SEND) out.add(new Plan("broker", "broker:" + e + ":" + k));
        }
        var close = new ArrayList<Plan>();
        for (int a = 0; a < events.size(); a++) for (int b = 0; b < events.size(); b++) {
            if (a != b && Events.key(events.get(a)).equals(Events.key(events.get(b)))) {
                if (a < b) notes.add("Events " + (a + 1) + " and " + (b + 1) + " have the same key, so one consumer gets both. They are not tried at the same moment.");
                continue;
            }
            for (int i = 1; i < kinds.get(a).size(); i++) for (int j = 1; j <= kinds.get(b).size(); j++) close.add(new Plan(a == b ? "same" : "pair", (a == b ? "same:" + a : "pair:" + a + ":" + b) + ":" + i + ":" + j));
        }
        int room = MAX_TRIALS - out.size();
        if (close.size() > room) {
            notes.add("There are " + close.size() + " ways for two consumers to take turns. " + room + " of them were tried, evenly spread.");
            for (int i = 0; i < room; i++) out.add(close.get((int) ((long) i * close.size() / room)));
        } else out.addAll(close);
        return out;
    }

    private End run(Trial t, String id) {
        String[] p = id.split(":");
        int[] n = new int[p.length];
        for (int i = 1; i < p.length; i++) n[i] = Integer.parseInt(p[i]);
        List<Integer> order = order();
        switch (p[0]) {
            case "plain" -> order.forEach(e -> t.serve("A", events.get(e), 1, -1, Trial.Trouble.NONE));
            case "again" -> order.forEach(e -> {
                t.serve("A", events.get(e), 1, -1, Trial.Trouble.NONE);
                if (e == n[1]) t.serve("A", events.get(e), 2, -1, Trial.Trouble.NONE);
            });
            case "late" -> {
                order.forEach(e -> t.serve("A", events.get(e), 1, -1, Trial.Trouble.NONE));
                t.serve("A", events.get(n[1]), 2, -1, Trial.Trouble.NONE);
            }
            case "die", "db", "alone", "broker" -> {
                var trouble = p[0].equals("die") ? Trial.Trouble.DIE : p[0].equals("alone") ? Trial.Trouble.FAIL_ALONE : Trial.Trouble.FAIL;
                order.forEach(e -> t.serve("A", events.get(e), 1, e == n[1] ? n[2] : -1, trouble));
            }
            case "pair", "same" -> {
                boolean same = p[0].equals("same");
                int a = n[1], b = same ? a : n[2];
                t.together(events.get(a), events.get(b), n[same ? 2 : 3], n[same ? 3 : 4]);
                order.stream().filter(e -> e != a && e != b).forEach(e -> t.serve("A", events.get(e), 1, -1, Trial.Trouble.NONE));
            }
            default -> throw new Unsupported("There is no trial " + id + ".");
        }
        World.State s = only(t.world.state());
        return new End(s, World.distinct(s).size() < s.sent().size(), t.neverAcknowledged);
    }

    /** The ends that count as right for a trial: the plain order, or either order when two events meet. */
    private List<World.State> right(String id) {
        String[] p = id.split(":");
        if (!p[0].equals("pair") && !p[0].equals("same")) return List.of(expected(order()));
        int a = Integer.parseInt(p[1]), b = p[0].equals("same") ? a : Integer.parseInt(p[2]);
        List<Integer> rest = order().stream().filter(e -> e != a && e != b).toList();
        var out = new ArrayList<World.State>();
        for (List<Integer> head : a == b ? List.of(List.of(a)) : List.of(List.of(a, b), List.of(b, a))) {
            var o = new ArrayList<>(head);
            o.addAll(rest);
            out.add(expected(o));
        }
        return out;
    }

    static List<Difference> differences(World.State got, World.State want) {
        var out = new ArrayList<Difference>();
        want.tables().forEach((name, w) -> {
            World.Table g = got.tables().get(name);
            var rows = new ArrayList<>(g.rows());
            var missing = new ArrayList<Map<String, String>>();
            for (var row : w.rows()) if (!rows.remove(row)) missing.add(row);
            for (var row : missing) {
                var twin = w.key().isEmpty() ? null : rows.stream().filter(r -> w.key().stream().allMatch(k -> Objects.equals(r.get(k), row.get(k)))).findFirst().orElse(null);
                if (twin == null) out.add(new Difference("missing row", name + " " + row(row), null, null));
                else {
                    rows.remove(twin);
                    String which = name + " " + String.join(" ", w.key().stream().map(row::get).toList());
                    row.forEach((c, v) -> {
                        if (!Objects.equals(v, twin.get(c))) out.add(new Difference("wrong value", which + ": " + c, twin.get(c), v));
                    });
                }
            }
            for (var row : rows) out.add(new Difference("extra row", name + " " + row(row), null, null));
        });
        var sent = World.distinct(got);
        var due = World.distinct(want);
        for (var m : due) if (!sent.contains(m)) out.add(new Difference("lost message", m.toString(), null, null));
        for (var m : sent) if (!due.contains(m)) out.add(new Difference("wrong message", m.toString(), null, null));
        return out;
    }

    private static String row(Map<String, String> row) {
        return String.join(", ", row.entrySet().stream().map(e -> e.getKey() + " " + e.getValue()).toList());
    }

    private List<Difference> judge(String id, World.State end) {
        List<Difference> best = null;
        for (World.State r : right(id)) {
            List<Difference> d = differences(end, r);
            if (best == null || d.size() < best.size()) best = d;
        }
        return best;
    }

    private List<List<Trial.Kind>> kinds() {
        var kinds = new ArrayList<List<Trial.Kind>>();
        try (var t = new Trial(src, schema, lines, false)) {
            for (var e : events) {
                var d = t.new Delivery("A", e, 1);
                while (!d.over) d.advance(Trial.Trouble.NONE, null);
                kinds.add(List.copyOf(d.passed));
                t.settle(d);
            }
        }
        return kinds;
    }

    public Report report() {
        expected(order());
        var notes = new ArrayList<String>();
        List<Plan> plans = plans(kinds(), notes);
        var tried = new LinkedHashMap<String, int[]>();
        var example = new LinkedHashMap<String, String[]>();
        int twice = 0;
        boolean silent = false;
        for (Plan p : plans) {
            if (System.nanoTime() - start > MAX_NANOS) throw new Unsupported("The bench ran out of time. Use fewer events or a shorter handler.");
            End end;
            try (var t = new Trial(src, schema, lines, false)) {
                end = run(t, p.id);
            }
            int[] n = tried.computeIfAbsent(p.row, r -> new int[2]);
            n[0]++;
            if (end.twice) twice++;
            silent |= end.neverAcknowledged;
            List<Difference> d = judge(p.id, end.state);
            if (!d.isEmpty()) {
                n[1]++;
                example.putIfAbsent(p.row, new String[] {d.get(0).text(), p.id});
            }
        }
        var rows = new ArrayList<Row>();
        int all = 0, wrong = 0;
        for (var r : ROWS.entrySet()) {
            int[] n = tried.getOrDefault(r.getKey(), new int[2]);
            String[] x = example.getOrDefault(r.getKey(), new String[2]);
            rows.add(new Row(r.getKey(), r.getValue(), n[0], n[1], x[0], x[1] != null ? x[1] : firstPlan(plans, r.getKey())));
            all += n[0];
            wrong += n[1];
        }
        if (twice > 0) notes.add("In " + twice + " of " + all + " trials a message goes out twice. That is normal for Kafka. Whoever reads the topic must drop repeats.");
        if (silent) notes.add("The handler can end without acknowledge(). Such an event comes back after a restart.");
        return new Report(wrong == 0, all, wrong, rows, notes, notRun());
    }

    private static String firstPlan(List<Plan> plans, String row) {
        return plans.stream().filter(p -> p.row.equals(row)).map(Plan::id).findFirst().orElse(null);
    }

    /** Statements that no trial reached: the sample events say nothing about them. */
    private List<Long> notRun() {
        var out = new TreeSet<Long>();
        new com.sun.source.util.TreeScanner<Void, Void>() {
            @Override
            public Void scan(com.sun.source.tree.Tree t, Void x) {
                if (t instanceof com.sun.source.tree.StatementTree s && !(t instanceof com.sun.source.tree.BlockTree) && !(t instanceof com.sun.source.tree.ClassTree)) out.add(src.line(s));
                return super.scan(t, x);
            }

            @Override
            public Void visitClass(com.sun.source.tree.ClassTree c, Void x) {
                for (var m : c.getMembers()) if (!(m instanceof com.sun.source.tree.VariableTree)) scan(m, x);
                return null;
            }

            @Override
            public Void visitMethod(com.sun.source.tree.MethodTree m, Void x) {
                return m.getReturnType() == null ? null : scan(m.getBody(), x);
            }

            @Override
            public Void visitCatch(com.sun.source.tree.CatchTree c, Void x) {
                return scan(c.getBlock(), x);
            }

            @Override
            public Void visitVariable(com.sun.source.tree.VariableTree v, Void x) {
                return scan(v.getInitializer(), x);
            }
        }.scan(src.unit, null);
        out.removeAll(lines);
        return List.copyOf(out);
    }

    public Replay replay(String id) {
        if (id == null || !id.matches("plain|(again|late):\\d|(die|db|alone|broker):\\d:\\d{1,2}|same:\\d:\\d{1,2}:\\d{1,2}|pair:\\d:\\d:\\d{1,2}:\\d{1,2}")) throw new Unsupported("There is no such trial.");
        String[] parts = id.split(":");
        if (parts.length > 1 && Integer.parseInt(parts[1]) >= events.size() || parts[0].equals("pair") && Integer.parseInt(parts[2]) >= events.size()) throw new Unsupported("There is no such trial.");
        expected(order());
        try (var t = new Trial(src, schema, lines, true)) {
            World.State before = only(t.world.state());
            End end = run(t, id);
            var steps = new ArrayList<Shown>();
            for (Trial.Step s : t.steps) {
                var saved = new ArrayList<String>();
                if (s.after() != null) {
                    World.State now = only(s.after());
                    for (Difference d : differences(now, before)) saved.add(change(d));
                    for (Difference d : differences(before, now)) if (d.kind.equals("missing row")) saved.add("new row in " + d.what);
                    before = now;
                }
                steps.add(new Shown(s.consumer(), s.event(), s.attempt(), s.line(), s.what(), s.result(), s.mark(), saved.stream().filter(Objects::nonNull).distinct().toList()));
            }
            List<Difference> d = judge(id, end.state);
            String row = parts[0].equals("late") ? "again" : parts[0].equals("alone") ? "db" : parts[0];
            return new Replay(id, ROWS.get(row), how(id), steps, d, d.stream().map(Difference::text).toList());
        }
    }

    private String how(String id) {
        String[] p = id.split(":");
        if (p.length == 1) return "Each event arrives once and nothing fails.";
        String a = Events.key(events.get(Integer.parseInt(p[1])));
        return switch (p[0]) {
            case "again" -> "Kafka delivers " + a + " twice in a row.";
            case "late" -> "Kafka delivers " + a + " a second time, after the other events.";
            case "die" -> "The process dies while it handles " + a + ". Kafka then delivers " + a + " again.";
            case "db" -> "One database call fails while " + a + " is handled, and its transaction with it, as in PostgreSQL. All later calls work.";
            case "alone" -> "One database call fails while " + a + " is handled, but its transaction goes on, as in MySQL. All later calls work.";
            case "broker" -> "The broker refuses one message while " + a + " is handled. All later sends work.";
            default -> {
                boolean same = p[0].equals("same");
                String b = same ? a : Events.key(events.get(Integer.parseInt(p[2])));
                String i = p[same ? 2 : 3], j = p[same ? 3 : 4];
                yield (same ? "Consumers A and B both hold " + a + ", as after a rebalance. " : "Consumer A handles " + a + ", consumer B handles " + b + ". ")
                    + "A pauses after " + i + (i.equals("1") ? " step" : " steps") + ", B does " + j + ", then A goes on to its end, then B.";
            }
        };
    }

    private static String change(Difference d) {
        return switch (d.kind) {
            case "wrong value" -> d.what + " " + d.expected + " → " + d.got;
            case "missing row" -> "row gone from " + d.what;
            default -> null;
        };
    }

    /** For a repair: the same ends as before without trouble, in each order of the events. */
    static String otherJob(Bench before, Bench after) {
        var was = before.ends();
        var now = after.ends();
        for (var e : was.entrySet()) {
            List<Difference> d = differences(now.get(e.getKey()), e.getValue());
            if (!d.isEmpty()) return d.get(0).text();
        }
        return null;
    }
}
