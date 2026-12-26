package bench;

import bench.Bench.Draft;
import bench.Bench.Report;
import com.github.javaparser.Position;
import com.github.javaparser.ast.Node;
import com.github.javaparser.ast.expr.AnnotationExpr;
import com.github.javaparser.ast.expr.Expression;
import com.github.javaparser.ast.expr.MarkerAnnotationExpr;
import com.github.javaparser.ast.expr.MethodCallExpr;
import com.github.javaparser.ast.expr.NormalAnnotationExpr;
import com.github.javaparser.ast.expr.StringLiteralExpr;
import com.github.javaparser.ast.stmt.CatchClause;
import com.github.javaparser.ast.stmt.ExpressionStmt;
import com.github.javaparser.ast.stmt.ReturnStmt;
import com.github.javaparser.ast.stmt.Statement;
import com.github.javaparser.ast.stmt.ThrowStmt;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.regex.Pattern;

/** The repairs a reviewer would ask for, as text edits, so the rest of the listener stays as it was written. */
class Rules {
    record Edited(Draft draft, List<String> changes) { }

    interface Rule {
        /** Null when this rule has nothing to change. */
        Edited apply(Bench bench, Draft d, Report r);
    }

    static final List<Rule> ALL = List.of(Rules::rollbackForChecked, Rules::waitForBroker, Rules::transaction, Rules::onlyOnce, Rules::lock,
            Rules::passOn);
    static final Pattern TABLE = Pattern.compile("(?i)CREATE\\s+TABLE\\s+(\\w+)\\s*\\(\\s*(\\w+)");
    private static final String MARKER = "processed_event";
    private static final String CHECKED = "(rollbackFor = Exception.class)";

    private final Handler h;
    private final Draft draft;
    private String schema;
    private final List<String> changes = new ArrayList<>();
    private final List<Edit> edits = new ArrayList<>();

    private record Edit(int from, int to, String text) { }

    private Rules(Bench bench, Draft d) {
        h = bench.handler;
        draft = d;
        schema = d.schema();
    }

    private static boolean fails(Report r, String... groups) {
        return r.groups().stream().anyMatch(g -> g.failed() > 0 && List.of(groups).contains(g.id()));
    }

    private Edited done() {
        if (changes.isEmpty()) {
            return null;
        }
        StringBuilder b = new StringBuilder(draft.code());
        edits.stream().sorted(Comparator.comparingInt(Edit::from).reversed()).forEach(e -> b.replace(e.from(), e.to(), e.text()));
        return new Edited(new Draft(b.toString(), schema, draft.events(), draft.key()), changes);
    }

    private int at(Position p) {
        int from = 0;
        for (int line = 1; line < p.line; line++) {
            from = draft.code().indexOf('\n', from) + 1;
        }
        return from + p.column - 1;
    }

    private int start(Node n) {
        return at(n.getBegin().orElseThrow());
    }

    private int end(Node n) {
        return at(n.getEnd().orElseThrow()) + 1;
    }

    private String source(Node n) {
        return draft.code().substring(start(n), end(n));
    }

    private String indent(Node n) {
        String line = draft.code().split("\n", -1)[Handler.line(n) - 1];
        return line.substring(0, line.length() - line.stripLeading().length());
    }

    private static Edited rollbackForChecked(Bench bench, Draft d, Report r) {
        Rules x = new Rules(bench, d);
        AnnotationExpr a = x.h.annotation;
        if (a == null || x.h.rollbackFor.contains("Exception") || x.h.rollbackFor.contains("Throwable") || x.h.entry.getThrownExceptions().isEmpty()) {
            return null;
        }
        if (a instanceof MarkerAnnotationExpr) {
            x.edits.add(new Edit(x.end(a), x.end(a), CHECKED));
        } else if (a instanceof NormalAnnotationExpr n) {
            var old = n.getPairs().stream().filter(p -> p.getNameAsString().equals("rollbackFor")).findFirst();
            old.ifPresentOrElse(p -> x.edits.add(new Edit(x.start(p.getValue()), x.end(p.getValue()), "Exception.class")), () -> x.edits.add(new Edit(x.end(a) - 1, x.end(a) - 1, ", rollbackFor = Exception.class")));
        } else {
            return null;
        }
        x.changes.add("Roll back on checked exceptions too. Without rollbackFor, @Transactional commits when get() throws ExecutionException.");
        return x.done();
    }

    private static Edited waitForBroker(Bench bench, Draft d, Report r) {
        if (!fails(r, "broker")) {
            return null;
        }
        Rules x = new Rules(bench, d);
        for (MethodCallExpr m : x.h.unit.findAll(MethodCallExpr.class)) {
            if (!m.getNameAsString().equals("send") || !"KafkaTemplate".equals(x.fieldType(m))) {
                continue;
            }
            Node up = m.getParentNode().orElse(null);
            if (up instanceof ExpressionStmt) {
                x.edits.add(new Edit(x.end(m), x.end(m), ".join()"));
            } else if (up instanceof MethodCallExpr c && c.getNameAsString().equals("whenComplete")) {
                x.edits.add(new Edit(x.end(m), x.end(c), ".join()"));
            }
        }
        if (!x.edits.isEmpty()) {
            x.changes.add("Wait for the broker with join(). A message that was not taken now throws, and the listener is tried again.");
        }
        return x.done();
    }

    private String fieldType(MethodCallExpr m) {
        String name = m.getScope().map(Expression::toString).orElse("").replaceFirst("^this\\.", "");
        return h.fields.get(name);
    }

    private static Edited transaction(Bench bench, Draft d, Report r) {
        Rules x = new Rules(bench, d);
        if (x.h.transactional) {
            return null;
        }
        AnnotationExpr last = x.h.entry.getAnnotations().getLast().orElseThrow();
        String text = "@Transactional" + (x.h.entry.getThrownExceptions().isEmpty() ? "" : CHECKED);
        x.edits.add(new Edit(x.end(last), x.end(last), "\n" + x.indent(x.h.entry) + text));
        var imports = x.h.unit.getImports();
        if (!imports.isEmpty() && imports.stream().noneMatch(i -> i.getNameAsString().endsWith(".Transactional"))) {
            int end = x.end(imports.getLast().orElseThrow());
            x.edits.add(new Edit(end, end, "\nimport org.springframework.transaction.annotation.Transactional;"));
        }
        x.changes.add("Put all statements in one transaction with @Transactional. After a crash the database holds all of the work or none.");
        return x.done();
    }

    private static Edited onlyOnce(Bench bench, Draft d, Report r) {
        Rules x = new Rules(bench, d);
        String id = Bench.idField(bench.events);
        String jdbc = x.h.fields.entrySet().stream().filter(f -> f.getValue().equals("JdbcTemplate")).map(e -> e.getKey()).findFirst().orElse(null);
        if (id == null || jdbc == null || d.code().toUpperCase().contains("ON CONFLICT")) {
            return null;
        }
        List<Statement> body = x.h.entry.getBody().orElseThrow().getStatements();
        String event = x.h.entry.getParameter(0).getNameAsString();
        String value = event + "." + id + "()";
        if (!(bench.events.getFirst().get(id) instanceof String)) {
            value = "String.valueOf(" + value + ")";
        }
        String table = null;
        String column = null;
        for (Statement s : body) {
            var insert = Pattern.compile("(?is)INSERT\\s+INTO\\s+(\\w+)\\s*\\(\\s*(\\w+)\\s*\\)").matcher(s.toString());
            if (insert.find() && s.toString().contains(id) && s instanceof ExpressionStmt) {
                table = insert.group(1);
                column = insert.group(2);
            }
        }
        if (table != null) {
            x.removeOldInsert(body, table);
        } else {
            var tables = TABLE.matcher(x.schema);
            while (tables.find()) {
                if (tables.group(1).equalsIgnoreCase(MARKER)) {
                    table = tables.group(1);
                    column = tables.group(2);
                }
            }
            if (table == null) {
                table = MARKER;
                column = "event_id";
                x.schema = closed(x.schema) + "\nCREATE TABLE " + MARKER + " (\n  event_id VARCHAR(80) PRIMARY KEY\n);";
                x.changes.add("Add the table " + MARKER + ", one row for each message that was handled.");
            }
        }
        String in = x.indent(x.h.entry) + "    ";
        String fresh = d.code().matches("(?s).*\\bfresh\\b.*") ? "firstTime" : "fresh";
        int at = x.start(x.h.entry.getBody().orElseThrow()) + 1;
        x.edits.add(new Edit(at, at, "\n" + in + "int " + fresh + " = " + jdbc + ".update(\n" + in + "    \"INSERT INTO " + table + " (" + column
                + ") VALUES (?) ON CONFLICT DO NOTHING\", " + value + ");\n" + in + "if (" + fresh + " == 0) {\n" + in + "    return;\n" + in + "}"));
        x.changes.add("Write the message id first, in the same transaction, and stop when it is there already. "
                + "The primary key decides, so two consumers cannot both think the message is new.");
        return x.done();
    }

    /** Our insert comes first, so an old one into the same table would now fail on the key. */
    private void removeOldInsert(List<Statement> body, String table) {
        Pattern insert = Pattern.compile("(?i)INSERT\\s+INTO\\s+" + table + "\\b");
        for (Statement s : body) {
            if (s instanceof ExpressionStmt && insert.matcher(s.toString()).find()) {
                int from = draft.code().lastIndexOf('\n', start(s));
                boolean ownLine = from >= 0 && draft.code().substring(from, start(s)).isBlank();
                edits.add(new Edit(ownLine ? from : start(s), end(s), ""));
            }
        }
    }

    private static Edited lock(Bench bench, Draft d, Report r) {
        if (!fails(r, "pair", "twin")) {
            return null;
        }
        Rules x = new Rules(bench, d);
        List<StringLiteralExpr> texts = x.h.unit.findAll(StringLiteralExpr.class);
        for (StringLiteralExpr t : texts) {
            var from = Pattern.compile("(?i)^\\s*SELECT\\b(?!.*\\b(COUNT|SUM|MAX|MIN|AVG|FOR\\s+UPDATE)\\b).*\\bFROM\\s+(\\w+)").matcher(t.asString());
            if (from.find() && texts.stream().anyMatch(u -> Pattern.compile("(?i)^\\s*UPDATE\\s+" + from.group(2) + "\\b").matcher(u.asString()).find())) {
                x.edits.add(new Edit(x.end(t) - 1, x.end(t) - 1, " FOR UPDATE"));
            }
        }
        if (!x.edits.isEmpty()) {
            x.changes.add("Lock the row while it is read with FOR UPDATE, so a second consumer waits and reads the new value.");
        }
        return x.done();
    }

    private static Edited passOn(Bench bench, Draft d, Report r) {
        Rules x = new Rules(bench, d);
        for (CatchClause c : x.h.unit.findAll(CatchClause.class)) {
            if (!c.getBody().findAll(ThrowStmt.class).isEmpty()) {
                continue;
            }
            String name = c.getParameter().getNameAsString();
            String text = x.h.entry.getThrownExceptions().isEmpty() ? "throw new IllegalStateException(" + name + ");" : "throw " + name + ";";
            Statement last = c.getBody().getStatements().getLast().orElse(null);
            if (last instanceof ReturnStmt) {
                x.edits.add(new Edit(x.start(last), x.end(last), text));
            } else if (last != null) {
                x.edits.add(new Edit(x.end(last), x.end(last), "\n" + x.indent(last) + text));
            } else {
                x.edits.add(new Edit(x.end(c.getBody()) - 1, x.end(c.getBody()) - 1, " " + text + " "));
            }
        }
        if (!x.edits.isEmpty()) {
            x.changes.add("Pass the caught error on. Swallowed, it looks like success, and Kafka does not send the message again.");
        }
        return x.done();
    }

    static String closed(String schema) {
        String s = schema.stripTrailing();
        return s.isEmpty() || s.endsWith(";") ? s : s + ";";
    }
}
