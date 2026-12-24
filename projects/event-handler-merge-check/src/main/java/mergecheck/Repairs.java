package mergecheck;

import com.sun.source.tree.BlockTree;
import com.sun.source.tree.CatchTree;
import com.sun.source.tree.ExpressionStatementTree;
import com.sun.source.tree.ExpressionTree;
import com.sun.source.tree.LambdaExpressionTree;
import com.sun.source.tree.LiteralTree;
import com.sun.source.tree.MemberSelectTree;
import com.sun.source.tree.MethodInvocationTree;
import com.sun.source.tree.ReturnTree;
import com.sun.source.tree.ThrowTree;
import com.sun.source.tree.Tree;
import com.sun.source.tree.VariableTree;
import com.sun.source.util.TreeScanner;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Locale;
import java.util.Set;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/** Repairs a rule can write. None of them is believed: the bench runs each one before it is shown. */
final class Repairs {
    record Repair(String title, String why, String source, String schema) {
    }

    private record Edit(int from, int to, String text) {
    }

    private final Source src;
    private final String schema;

    private Repairs(Source src, String schema) {
        this.src = src;
        this.schema = schema;
    }

    interface Rule {
        Repair write(Repairs r);
    }

    static final List<Rule> RULES = List.of(Repairs::transaction, Repairs::rethrow, Repairs::lock, Repairs::outbox, Repairs::remember, Repairs::acknowledgeLast);

    static Repair write(Rule rule, String source, String schema) {
        return rule.write(new Repairs(new Source(source), schema));
    }

    private String apply(List<Edit> edits) {
        var out = new StringBuilder(src.text);
        edits.stream().sorted(Comparator.comparingInt((Edit e) -> e.from).reversed()).forEach(e -> out.replace(e.from, e.to, e.text));
        return out.toString();
    }

    private String indent(int at) {
        int from = src.text.lastIndexOf('\n', at - 1) + 1;
        int to = from;
        while (to < src.text.length() && (src.text.charAt(to) == ' ' || src.text.charAt(to) == '\t')) to++;
        return src.text.substring(from, to);
    }

    /** A file with imports needs the new one too. A pasted class without imports stays without. */
    private void needs(List<Edit> edits, String name) {
        var imports = src.unit.getImports();
        if (imports.isEmpty() || imports.stream().anyMatch(i -> i.getQualifiedIdentifier().toString().equals(name) || i.getQualifiedIdentifier().toString().equals(name.replaceAll("\\.\\w+$", ".*")))) return;
        int at = src.end(imports.get(imports.size() - 1));
        edits.add(new Edit(at, at, "\nimport " + name + ";"));
    }

    private static <T extends Tree> List<T> all(Tree in, Class<T> kind) {
        var out = new ArrayList<T>();
        new TreeScanner<Void, Void>() {
            @Override
            public Void scan(Tree t, Void x) {
                if (kind.isInstance(t)) out.add(kind.cast(t));
                return super.scan(t, x);
            }
        }.scan(in, null);
        return out;
    }

    private String field(String type) {
        for (VariableTree f : src.listener.owner().fields()) if (Source.simple(f.getType()).equals(type)) return f.getName().toString();
        return null;
    }

    private Repair transaction() {
        if (src.listener.transactional()) return null;
        boolean inside = src.types.values().stream().flatMap(t -> t.methods().stream()).anyMatch(Source.Method::transactional);
        int at = src.start(src.listener.tree());
        var edits = new ArrayList<Edit>();
        edits.add(new Edit(at, at, "@Transactional\n" + indent(at)));
        needs(edits, "org.springframework.transaction.annotation.Transactional");
        return new Repair("Start the transaction at the listener",
            inside ? "The listener calls a method of its own class. Such a call does not pass Spring's proxy, so @Transactional on that method does nothing and each statement is saved alone."
                : "No transaction is open, so each statement is saved alone. A crash in between leaves half of the work.",
            apply(edits), schema);
    }

    private Repair rethrow() {
        var edits = new ArrayList<Edit>();
        for (CatchTree c : all(src.unit, CatchTree.class)) {
            String type = Source.simple(c.getParameter().getType());
            if (!Set.of("Exception", "RuntimeException", "DataAccessException", "KafkaException", "NestedRuntimeException").contains(type) || !all(c.getBlock(), ThrowTree.class).isEmpty()) continue;
            var returns = all(c.getBlock(), ReturnTree.class);
            if (returns.stream().anyMatch(r -> r.getExpression() != null)) continue;
            int end = src.end(c.getBlock()) - 1;
            for (ReturnTree r : returns) edits.add(new Edit(src.start(r), src.end(r), "throw " + c.getParameter().getName() + ";"));
            if (returns.isEmpty()) edits.add(new Edit(end, end, "    throw " + c.getParameter().getName() + ";\n" + indent(end)));
        }
        return edits.isEmpty() ? null : new Repair("Let the failure out of the catch block",
            "The catch block only logs. The listener then ends normally, Kafka counts the event as done, and it never comes back.", apply(edits), schema);
    }

    private Repair lock() {
        String upper = src.text.toUpperCase(Locale.ROOT);
        var edits = new ArrayList<Edit>();
        for (MethodInvocationTree call : all(src.unit, MethodInvocationTree.class)) {
            if (!(call.getMethodSelect() instanceof MemberSelectTree m) || !m.getIdentifier().toString().startsWith("query") || call.getArguments().isEmpty()) continue;
            if (!(call.getArguments().get(0) instanceof LiteralTree l) || !(l.getValue() instanceof String sql)) continue;
            Matcher table = Pattern.compile("(?i)\\bFROM\\s+(\\w+)").matcher(sql);
            if (!table.find() || Pattern.compile("(?i)FOR\\s+UPDATE|\\b(COUNT|SUM|MIN|MAX|AVG)\\s*\\(|\\bGROUP\\b|\\bJOIN\\b").matcher(sql).find()) continue;
            if (!Pattern.compile("\\bUPDATE\\s+" + table.group(1).toUpperCase(Locale.ROOT) + "\\b").matcher(upper).find()) continue;
            int end = src.end(l) - (src.text.startsWith("\"\"\"", src.end(l) - 3) ? 3 : 1);
            edits.add(new Edit(end, end, " FOR UPDATE"));
        }
        return edits.isEmpty() ? null : new Repair("Lock the row while it is being counted",
            "The handler reads a value, calculates in Java and writes the result. A second consumer can read the same old value, and one of the two changes is lost.", apply(edits), schema);
    }

    private Repair outbox() {
        String jdbc = field("JdbcTemplate");
        if (jdbc == null) return null;
        var edits = new ArrayList<Edit>();
        for (ExpressionStatementTree s : all(src.unit, ExpressionStatementTree.class)) {
            MethodInvocationTree send = send(s.getExpression());
            if (send == null) continue;
            List<? extends ExpressionTree> a = send.getArguments();
            String key = a.size() == 3 ? text(a.get(1)) : "null";
            edits.add(new Edit(src.start(s), src.end(s), jdbc + ".update(\"INSERT INTO outbox (topic, msg_key, payload) VALUES (?, ?, ?)\",\n" + indent(src.start(s)) + "    " + text(a.get(0)) + ", " + key + ", " + text(a.get(a.size() - 1)) + ");"));
        }
        if (edits.isEmpty()) return null;
        String tables = schema.toLowerCase(Locale.ROOT).matches("(?s).*create\\s+table\\s+outbox\\b.*") ? schema
            : schema.stripTrailing() + "\nCREATE TABLE outbox (\n  id       BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,\n  topic    VARCHAR(200) NOT NULL,\n  msg_key  VARCHAR(200),\n  payload  VARCHAR(4000) NOT NULL\n);\n";
        return new Repair("Write the message to an outbox table",
            "send() does not wait for the broker and is not part of the transaction. A row in the same transaction is saved with the rest or not at all. You still need a relay that sends these rows. The bench plays that relay.",
            apply(edits), tables);
    }

    private String text(Tree t) {
        return src.text.substring(src.start(t), src.end(t));
    }

    private MethodInvocationTree send(ExpressionTree e) {
        String kafka = field("KafkaTemplate");
        if (!(e instanceof MethodInvocationTree c) || !(c.getMethodSelect() instanceof MemberSelectTree m) || kafka == null) return null;
        String name = m.getIdentifier().toString();
        if (name.equals("send") && (m.getExpression().toString().equals(kafka) || m.getExpression().toString().equals("this." + kafka)) && c.getArguments().size() >= 2 && c.getArguments().size() <= 3) return c;
        return name.equals("join") || name.equals("get") ? send(m.getExpression()) : null;
    }

    private Repair remember() {
        String jdbc = field("JdbcTemplate");
        Source.Type event = src.types.get(Source.simple(src.event.getType()));
        if (jdbc == null || event.parts().isEmpty() || src.text.contains("processed_event") || src.listener.tree().getBody() == null) return null;
        String id = src.event.getName() + "." + event.parts().get(0).getName() + "()";
        BlockTree body = src.listener.tree().getBody();
        String in = indent(src.start(src.listener.tree())) + "    ";
        int at = src.start(body) + 1;
        String code = "\n" + in + "Integer seen = " + jdbc + ".queryForObject(\"SELECT COUNT(*) FROM processed_event WHERE event_id = ?\", Integer.class, " + id + ");\n"
            + in + "if (seen > 0) {\n" + (src.acknowledgment == null ? "" : in + "    " + src.acknowledgment.getName() + ".acknowledge();\n") + in + "    return;\n" + in + "}\n"
            + in + jdbc + ".update(\"INSERT INTO processed_event (event_id) VALUES (?)\", " + id + ");";
        return new Repair("Remember which events are done",
            "Kafka can deliver an event twice, and nothing here notices. The primary key of the new table lets only one delivery through. This takes " + event.parts().get(0).getName() + " as the name of the event.",
            apply(List.of(new Edit(at, at, code))), schema.stripTrailing() + "\nCREATE TABLE processed_event (event_id VARCHAR(200) PRIMARY KEY);\n");
    }

    private Repair acknowledgeLast() {
        if (src.acknowledgment == null || src.listener.tree().getBody() == null) return null;
        BlockTree body = src.listener.tree().getBody();
        String ack = src.acknowledgment.getName() + ".acknowledge()";
        var calls = body.getStatements().stream().filter(s -> s instanceof ExpressionStatementTree e && e.getExpression().toString().equals(ack)).toList();
        if (calls.size() != 1 || !all(body, ReturnTree.class).stream().allMatch(r -> inLambda(body, r)) || body.getStatements().indexOf(calls.get(0)) == body.getStatements().size() - 1) return null;
        int from = src.start(calls.get(0)), to = src.end(calls.get(0));
        int line = src.text.lastIndexOf('\n', from) + 1;
        if (src.text.substring(line, from).isBlank() && to < src.text.length() && src.text.charAt(to) == '\n') {
            from = line;
            to++;
        }
        int end = src.end(body) - 1;
        return new Repair("Acknowledge after the work, not before",
            "Once acknowledged, Kafka does not deliver the event again. A crash after that line loses the event.",
            apply(List.of(new Edit(from, to, ""), new Edit(end, end, "    " + ack + ";\n" + indent(end)))), schema);
    }

    private static boolean inLambda(Tree body, ReturnTree r) {
        return all(body, LambdaExpressionTree.class).stream().anyMatch(l -> all(l, ReturnTree.class).contains(r));
    }
}
