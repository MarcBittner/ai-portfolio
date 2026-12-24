package mergecheck;

import com.sun.source.tree.AnnotationTree;
import com.sun.source.tree.AssignmentTree;
import com.sun.source.tree.ClassTree;
import com.sun.source.tree.CompilationUnitTree;
import com.sun.source.tree.MethodTree;
import com.sun.source.tree.ModifiersTree;
import com.sun.source.tree.Tree;
import com.sun.source.tree.VariableTree;
import com.sun.source.util.JavacTask;
import com.sun.source.util.SourcePositions;
import com.sun.source.util.Trees;
import java.io.IOException;
import java.io.Writer;
import java.net.URI;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import javax.lang.model.element.Modifier;
import javax.tools.Diagnostic;
import javax.tools.DiagnosticCollector;
import javax.tools.JavaCompiler;
import javax.tools.JavaFileObject;
import javax.tools.SimpleJavaFileObject;
import javax.tools.ToolProvider;

/** The pasted Java, parsed by the JDK's own parser. It is read, never compiled or loaded. */
public final class Source {
    static final int MAX_CHARS = 20_000;

    record Method(Type owner, MethodTree tree, boolean transactional, boolean rollbackForChecked) {
        String name() {
            return tree.getName().toString();
        }
    }

    record Type(String name, String parent, ClassTree tree, List<VariableTree> parts, List<VariableTree> fields, List<Method> methods, boolean slf4j) {
        boolean isRecord() {
            return tree.getKind() == Tree.Kind.RECORD;
        }
    }

    final String text;
    final CompilationUnitTree unit;
    final SourcePositions positions;
    final Map<String, Type> types = new LinkedHashMap<>();
    final Method listener;
    final VariableTree event;
    final VariableTree acknowledgment;

    Source(String text) {
        if (text == null || text.isBlank()) throw new Unsupported("Paste a handler first.");
        if (text.length() > MAX_CHARS) throw new Unsupported("The handler is longer than 20,000 characters.");
        if (text.lines().count() > 800) throw new Unsupported("The handler is longer than 800 lines.");
        shallow(text);
        this.text = text;
        JavaCompiler compiler = ToolProvider.getSystemJavaCompiler();
        var problems = new DiagnosticCollector<JavaFileObject>();
        var file = new SimpleJavaFileObject(URI.create("string:///Handler.java"), JavaFileObject.Kind.SOURCE) {
            @Override
            public CharSequence getCharContent(boolean ignoreEncodingErrors) {
                return text;
            }
        };
        try {
            var task = (JavacTask) compiler.getTask(Writer.nullWriter(), null, problems, List.of("-proc:none"), null, List.of(file));
            unit = task.parse().iterator().next();
            positions = Trees.instance(task).getSourcePositions();
        } catch (IOException | RuntimeException | StackOverflowError e) {
            throw new Unsupported("The handler could not be read as Java.");
        }
        problems.getDiagnostics().stream().filter(d -> d.getKind() == Diagnostic.Kind.ERROR).findFirst().ifPresent(d -> {
            throw new Unsupported(d.getLineNumber(), "not valid Java: " + d.getMessage(Locale.ENGLISH).lines().findFirst().orElse("") + ".");
        });
        for (Tree t : unit.getTypeDecls()) if (t instanceof ClassTree c) add(c);

        var listeners = types.values().stream().flatMap(t -> t.methods.stream()).filter(m -> has(m.tree.getModifiers(), "KafkaListener")).toList();
        if (listeners.isEmpty()) throw new Unsupported("No method has @KafkaListener.");
        if (listeners.size() > 1) throw new Unsupported(line(listeners.get(1).tree), "a second @KafkaListener. The bench checks one at a time.");
        listener = listeners.get(0);
        VariableTree found = null, ack = null;
        for (VariableTree p : listener.tree.getParameters()) {
            if (simple(p.getType()).equals("Acknowledgment")) ack = p;
            else if (found == null) found = p;
            else throw new Unsupported(line(p), "the bench passes the event and an Acknowledgment, not " + p + ".");
        }
        if (found == null) throw new Unsupported(line(listener.tree), "the listener takes no event.");
        event = found;
        acknowledgment = ack;
        Type type = types.get(simple(event.getType()));
        if (type == null || !type.isRecord()) throw new Unsupported(line(event), "add the event as a record, for example: record " + simple(event.getType()) + "(String id, int amount) {}");
    }

    /** The parser calls itself for each bracket, so thousands of them would exhaust its stack. */
    private static void shallow(String text) {
        int deep = 0;
        for (char c : text.toCharArray()) {
            if (c == '(' || c == '{' || c == '[') deep++;
            else if (c == ')' || c == '}' || c == ']') deep = Math.max(0, deep - 1);
            if (deep > 100) throw new Unsupported("The handler is nested too deeply for the bench.");
        }
    }

    private void add(ClassTree c) {
        String name = c.getSimpleName().toString();
        var fields = new ArrayList<VariableTree>();
        var parts = new ArrayList<VariableTree>();
        var methods = new ArrayList<Method>();
        boolean record = c.getKind() == Tree.Kind.RECORD;
        if (!record && c.getKind() != Tree.Kind.CLASS) throw new Unsupported(line(c), "the bench reads classes and records only.");
        var type = new Type(name, c.getExtendsClause() == null ? null : simple(c.getExtendsClause()), c, parts, fields, methods, has(c.getModifiers(), "Slf4j"));
        if (types.put(name, type) != null) throw new Unsupported(line(c), name + " is there twice.");
        AnnotationTree wide = annotation(c.getModifiers(), "Transactional");
        for (Tree m : c.getMembers()) {
            if (m instanceof ClassTree inner) add(inner);
            else if (m instanceof VariableTree v) (record && !v.getModifiers().getFlags().contains(Modifier.STATIC) ? parts : fields).add(v);
            else if (m instanceof MethodTree method && method.getReturnType() != null) {
                AnnotationTree own = annotation(method.getModifiers(), "Transactional");
                // Spring's proxy only sees calls to methods that are not private.
                boolean open = !method.getModifiers().getFlags().contains(Modifier.PRIVATE);
                AnnotationTree t = own != null ? own : method.getModifiers().getFlags().contains(Modifier.PUBLIC) ? wide : null;
                methods.add(new Method(type, method, open && t != null, t != null && rollsBackChecked(t)));
            }
        }
    }

    private boolean rollsBackChecked(AnnotationTree t) {
        boolean checked = false;
        for (Tree a : t.getArguments()) {
            String key = a instanceof AssignmentTree x ? x.getVariable().toString() : "value";
            String value = a instanceof AssignmentTree x ? x.getExpression().toString() : a.toString();
            if (key.equals("rollbackFor") && (value.equals("Exception.class") || value.equals("Throwable.class"))) checked = true;
            else if (key.equals("propagation") && value.endsWith("REQUIRED") || key.equals("timeout") || key.equals("isolation") && value.endsWith("READ_COMMITTED")) continue;
            else throw new Unsupported(line(t), "the bench does not know @Transactional(" + a + ").");
        }
        return checked;
    }

    static boolean has(ModifiersTree m, String annotation) {
        return annotation(m, annotation) != null;
    }

    static AnnotationTree annotation(ModifiersTree m, String name) {
        for (AnnotationTree a : m.getAnnotations()) if (simple(a.getAnnotationType()).equals(name)) return a;
        return null;
    }

    static String simple(Tree type) {
        if (type == null) return "var";
        String s = type.toString().replaceAll("<.*>", "").trim();
        return s.substring(s.lastIndexOf('.') + 1);
    }

    long line(Tree t) {
        long at = positions.getStartPosition(unit, t);
        return at < 0 ? 0 : unit.getLineMap().getLineNumber(at);
    }

    int start(Tree t) {
        return (int) positions.getStartPosition(unit, t);
    }

    int end(Tree t) {
        return (int) positions.getEndPosition(unit, t);
    }
}
