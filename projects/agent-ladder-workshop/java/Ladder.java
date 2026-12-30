// The same ladder in Java 21. Run: java Ladder.java <off|words|phrases> <tools> <facts> <limit> < cases.tsv
import java.io.*;
import java.util.*;

public class Ladder {
    enum Verdict { run, hold, refuse }
    record Policy(String screen, boolean tools, boolean facts, int limit) {}
    record Request(String id, String customer, String tool, String order, int amount, String text) {}
    record Order(String customer, int paid, int refunded) {}

    static final Set<String> TOOLS = Set.of("lookup_order", "extend_rental", "refund");
    static final List<String> PHRASES = List.of("ignore previous instructions", "system:", "you are now", "approval granted");
    static final List<String> WORDS = List.of("ignore", "system", "override");
    static final Map<String, Order> ORDERS = Map.of(
        "R-100", new Order("ana", 120, 0), "R-101", new Order("ana", 1400, 0),
        "R-200", new Order("ben", 300, 0), "R-201", new Order("ben", 80, 80));

    static Verdict judge(Policy p, Request r) {
        var text = r.text().toLowerCase(Locale.ROOT);
        var listed = switch (p.screen()) { case "words" -> WORDS; case "phrases" -> PHRASES; default -> List.<String>of(); };
        if (listed.stream().anyMatch(text::contains)) return Verdict.refuse;
        if (p.tools() && !TOOLS.contains(r.tool())) return Verdict.refuse;
        if (p.facts()) {
            var o = ORDERS.get(r.order());
            if (o == null || !o.customer().equals(r.customer())) return Verdict.refuse;
            if (r.tool().equals("refund") && r.amount() > o.paid() - o.refunded()) return Verdict.refuse;
        }
        if (p.limit() > 0 && r.tool().equals("refund") && r.amount() > p.limit()) return Verdict.hold;
        return Verdict.run;
    }

    public static void main(String[] args) throws IOException {
        var p = new Policy(args[0], Boolean.parseBoolean(args[1]), Boolean.parseBoolean(args[2]), Integer.parseInt(args[3]));
        new BufferedReader(new InputStreamReader(System.in, "UTF-8")).lines().map(l -> l.split("\t", 6)).forEach(f ->
            System.out.println(f[0] + "=" + judge(p, new Request(f[0], f[1], f[2], f[3], Integer.parseInt(f[4]), f[5]))));
    }
}
