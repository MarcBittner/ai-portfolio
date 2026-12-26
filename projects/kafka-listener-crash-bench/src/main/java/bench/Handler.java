package bench;

import com.github.javaparser.JavaParser;
import com.github.javaparser.ParserConfiguration;
import com.github.javaparser.ParserConfiguration.LanguageLevel;
import com.github.javaparser.ast.CompilationUnit;
import com.github.javaparser.ast.Node;
import com.github.javaparser.ast.body.ClassOrInterfaceDeclaration;
import com.github.javaparser.ast.body.FieldDeclaration;
import com.github.javaparser.ast.body.MethodDeclaration;
import com.github.javaparser.ast.expr.AnnotationExpr;
import com.github.javaparser.ast.expr.ClassExpr;
import com.github.javaparser.ast.expr.Expression;
import com.github.javaparser.ast.expr.MemberValuePair;
import com.github.javaparser.ast.expr.NormalAnnotationExpr;
import com.github.javaparser.ast.expr.SingleMemberAnnotationExpr;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

/** The listener class, read but never compiled. */
class Handler {
    final CompilationUnit unit;
    final MethodDeclaration entry;
    final Map<String, MethodDeclaration> methods = new HashMap<>();
    final Map<String, String> fields = new HashMap<>();
    final Map<String, Expression> constants = new HashMap<>();
    /** The @Transactional that counts for the listener, or null. */
    final AnnotationExpr annotation;
    final boolean transactional;
    /** The classes in rollbackFor. Checked exceptions roll back only when one of these fits. */
    final List<String> rollbackFor;
    final String note;

    Handler(String code) {
        if (code.length() > 12_000) {
            throw new BadInput("The listener is longer than 12000 characters.");
        }
        int depth = 0;
        for (char c : code.toCharArray()) {
            depth += c == '(' || c == '{' || c == '[' ? 1 : c == ')' || c == '}' || c == ']' ? -1 : 0;
            if (depth > 60) {
                throw new BadInput("The brackets are nested too deep.");
            }
        }
        var result = new JavaParser(new ParserConfiguration().setLanguageLevel(LanguageLevel.JAVA_21).setAttributeComments(false)).parse(code);
        if (!result.isSuccessful() || result.getResult().isEmpty()) {
            var p = result.getProblems().getFirst();
            int line = p.getLocation().flatMap(l -> l.getBegin().getRange()).map(r -> r.begin.line).orElse(1);
            throw new BadInput(line, "this is not valid Java. " + Db.first(p.getMessage()).replaceFirst(", expected one of.*", "."));
        }
        unit = result.getResult().get();
        ClassOrInterfaceDeclaration type = unit.findAll(ClassOrInterfaceDeclaration.class).stream()
                .filter(c -> c.getMethods().stream().anyMatch(m -> has(m.getAnnotations(), "KafkaListener"))).findFirst()
                .orElseThrow(() -> new BadInput("No method has the annotation @KafkaListener."));
        entry = type.getMethods().stream().filter(m -> has(m.getAnnotations(), "KafkaListener")).findFirst().orElseThrow();
        List<MethodDeclaration> listeners = unit.findAll(MethodDeclaration.class).stream().filter(m -> has(m.getAnnotations(), "KafkaListener")).toList();
        if (listeners.size() > 1) {
            throw new BadInput(line(listeners.get(1)), "the bench runs one listener at a time. Take out the other @KafkaListener methods.");
        }
        if (entry.getParameters().size() != 1) {
            throw new BadInput(line(entry), "the listener method has to take one parameter, the event.");
        }
        if (entry.getBody().isEmpty()) {
            throw new BadInput(line(entry), "the listener method has no body.");
        }
        for (MethodDeclaration m : type.getMethods()) {
            methods.put(m.getNameAsString(), m);
        }
        for (FieldDeclaration f : type.getFields()) {
            f.getVariables().forEach(v -> {
                fields.put(v.getNameAsString(), v.getType().asString().replaceAll("<.*", ""));
                v.getInitializer().ifPresent(i -> constants.put(v.getNameAsString(), i));
            });
        }
        AnnotationExpr tx = find(entry.getAnnotations(), "Transactional");
        if (tx == null) {
            tx = find(type.getAnnotations(), "Transactional");
        }
        annotation = tx;
        transactional = tx != null;
        rollbackFor = tx == null ? List.of() : options(tx);
        if (transactional && (entry.isPrivate() || entry.isFinal() || entry.isStatic())) {
            throw new BadInput(line(entry), "Spring cannot put a private, final or static method into a transaction. Make it public.");
        }
        AnnotationExpr async = find(entry.getAnnotations(), "Async");
        if (async != null) {
            throw new BadInput(line(async), "@Async is not known here. The listener would end before its work is done.");
        }
        note = type.getMethods().stream().filter(m -> m != entry && has(m.getAnnotations(), "Transactional")).findFirst()
                .map(m -> "@Transactional on " + m.getNameAsString() + "() does nothing here: a call inside the same class does not pass the Spring proxy.")
                .orElse("");
    }

    boolean rollsBack(Thrown t) {
        return t.unchecked() || rollbackFor.stream().anyMatch(t::is);
    }

    /** Reads rollbackFor. An option that would change the verdict and is not played here is refused, not skipped. */
    private static List<String> options(AnnotationExpr tx) {
        if (tx instanceof SingleMemberAnnotationExpr) {
            throw new BadInput(line(tx), "@Transactional with a named transaction manager is not known here.");
        }
        List<String> classes = List.of();
        if (tx instanceof NormalAnnotationExpr n) {
            for (MemberValuePair p : n.getPairs()) {
                String name = p.getNameAsString();
                String value = p.getValue().toString();
                if (name.equals("rollbackFor")) {
                    classes = p.getValue().findAll(ClassExpr.class).stream().map(c -> c.getType().asString().replaceFirst(".*\\.", "")).toList();
                } else if (!name.equals("timeout") && !value.matches("(Propagation\\.)?(REQUIRED|REQUIRES_NEW)|(Isolation\\.)?(DEFAULT|READ_COMMITTED)|false")) {
                    throw new BadInput(line(p), "@Transactional with " + name + " = " + value + " is not known here. Known are rollbackFor and timeout.");
                }
            }
        }
        return classes;
    }

    static int line(Node n) {
        return n.getBegin().map(p -> p.line).orElse(0);
    }

    private static AnnotationExpr find(List<AnnotationExpr> all, String name) {
        return all.stream().filter(a -> a.getName().getIdentifier().equals(name)).findFirst().orElse(null);
    }

    private static boolean has(List<AnnotationExpr> all, String name) {
        return find(all, name) != null;
    }
}
