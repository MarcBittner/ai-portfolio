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
import com.github.javaparser.ast.expr.Expression;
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
    /** Checked exceptions roll back only when the annotation asks for it. */
    final boolean rollbackForChecked;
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
        rollbackForChecked = tx != null && tx.toString().matches("(?s).*rollbackFor\\s*=\\s*\\{?\\s*(Exception|Throwable)\\.class.*");
        note = type.getMethods().stream().filter(m -> m != entry && has(m.getAnnotations(), "Transactional")).findFirst()
                .map(m -> "@Transactional on " + m.getNameAsString() + "() does nothing here: a call inside the same class does not pass the Spring proxy.")
                .orElse("");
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
