package mergecheck;

import java.util.ArrayList;
import java.util.List;

/** Finds the next repair and lets the bench judge it, whoever wrote it. */
public final class Workshop {
    public record Line(String mark, String text) {
    }

    public record Offer(String by, String title, String why, String source, String schema, List<Line> diff, List<Line> tables, Bench.Report before, Bench.Report after, String note) {
    }

    /** What a model proposes, or why there is nothing. */
    public record Draft(String title, String why, String source, String schema, String problem) {
    }

    public interface Writer {
        Draft write(Bench.Input in, Bench.Report report);
    }

    /** A visitor's page gives up after 70 seconds. */
    private static final long MAX_NANOS = 25_000_000_000L;

    private Workshop() {
    }

    public static Offer next(Bench.Input in, Writer writer) {
        var bench = new Bench(in);
        Bench.Report before = bench.report();
        if (before.merge()) return new Offer("none", null, null, null, null, null, null, before, null, "Nothing is left to repair.");
        String note = "No language model is connected. This repair comes from a fixed list.";
        if (writer != null) {
            Draft d = writer.write(in, before);
            note = d.problem;
            if (note == null) {
                Verdict v = judge(in, before, d.source, d.schema);
                if (v.refused == null) return offer("model", d.title, d.why, in, d.source, d.schema, before, v.report, null);
                note = "The language model's repair was thrown away: " + v.refused;
            }
            note += " This repair comes from a fixed list.";
        }
        // A repair can depend on the one before it, so those that do not help alone are kept and tried together.
        String source = in.source(), schema = in.schema();
        var titles = new ArrayList<String>();
        var whys = new ArrayList<String>();
        String left = " No repair of the fixed list passes the bench. This one needs you.";
        long start = System.nanoTime();
        for (Repairs.Rule rule : Repairs.RULES) {
            if (System.nanoTime() - start > MAX_NANOS) {
                left = " The bench ran out of time before it had tried all repairs of the fixed list.";
                break;
            }
            Repairs.Repair alone = Repairs.write(rule, in.source(), in.schema());
            if (alone == null) continue;
            Verdict v = judge(in, before, alone.source(), alone.schema());
            if (v.refused == null) return offer("rule", alone.title(), alone.why(), in, alone.source(), alone.schema(), before, v.report, note);
            Repairs.Repair more = Repairs.write(rule, source, schema);
            if (more == null) continue;
            source = more.source();
            schema = more.schema();
            titles.add(more.title());
            whys.add(more.why());
            if (titles.size() == 1) continue;
            v = judge(in, before, source, schema);
            if (v.refused == null) return offer("rule", String.join(", and ", titles), String.join(" ", whys), in, source, schema, before, v.report, note);
        }
        return new Offer("none", null, null, null, null, null, null, before, null, note.replace(" This repair comes from a fixed list.", "") + left);
    }

    record Verdict(Bench.Report report, String refused) {
    }

    /** A repair must do the same job, settle at least one kind of trouble, and break nothing that worked. */
    static Verdict judge(Bench.Input in, Bench.Report before, String source, String schema) {
        try {
            var old = new Bench(in);
            var now = new Bench(new Bench.Input(source, schema, in.events()), old.tables());
            if (!now.tables().containsAll(old.tables())) return new Verdict(null, "it drops a table.");
            String other = Bench.otherJob(old, now);
            if (other != null) return new Verdict(null, "it does a different job. " + other + ".");
            Bench.Report after = now.report();
            boolean solved = false;
            for (int i = 0; i < before.rows().size(); i++) {
                Bench.Row b = before.rows().get(i), a = after.rows().get(i);
                if (b.wrong() == 0 && a.wrong() > 0) return new Verdict(null, "it breaks a case that worked: " + a.name() + ".");
                solved |= b.wrong() > 0 && a.wrong() == 0;
            }
            if (!solved) return new Verdict(null, "it does not settle any kind of trouble.");
            return new Verdict(after, null);
        } catch (Unsupported e) {
            return new Verdict(null, e.getMessage());
        }
    }

    private static Offer offer(String by, String title, String why, Bench.Input in, String source, String schema, Bench.Report before, Bench.Report after, String note) {
        return new Offer(by, title, why, source, schema, diff(in.source(), source), diff(in.schema(), schema), before, after, note);
    }

    /** Longest common lines, with two lines of surroundings. */
    static List<Line> diff(String from, String to) {
        String[] a = from.split("\\R", -1), b = to.split("\\R", -1);
        int[][] same = new int[a.length + 1][b.length + 1];
        for (int i = a.length - 1; i >= 0; i--) for (int j = b.length - 1; j >= 0; j--) same[i][j] = a[i].equals(b[j]) ? same[i + 1][j + 1] + 1 : Math.max(same[i + 1][j], same[i][j + 1]);
        var all = new ArrayList<Line>();
        int i = 0, j = 0;
        while (i < a.length || j < b.length) {
            if (i < a.length && j < b.length && a[i].equals(b[j])) {
                all.add(new Line(" ", a[i++]));
                j++;
            } else if (i < a.length && (j == b.length || same[i + 1][j] >= same[i][j + 1])) all.add(new Line("-", a[i++]));
            else all.add(new Line("+", b[j++]));
        }
        var out = new ArrayList<Line>();
        boolean gap = false;
        for (int k = 0; k < all.size(); k++) {
            boolean near = false;
            for (int n = Math.max(0, k - 2); n <= Math.min(all.size() - 1, k + 2); n++) near |= !all.get(n).mark.equals(" ");
            if (near) {
                if (gap && !out.isEmpty()) out.add(new Line("…", ""));
                out.add(all.get(k));
            }
            gap = !near;
        }
        return out;
    }
}
