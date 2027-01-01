package app.map;

import com.github.javaparser.JavaParser;
import com.github.javaparser.ParserConfiguration;
import com.github.javaparser.ast.CompilationUnit;
import com.github.javaparser.ast.Node;
import com.github.javaparser.ast.body.ClassOrInterfaceDeclaration;
import com.github.javaparser.ast.body.MethodDeclaration;
import com.github.javaparser.ast.body.VariableDeclarator;
import com.github.javaparser.ast.expr.BinaryExpr;
import com.github.javaparser.ast.expr.Expression;
import com.github.javaparser.ast.expr.MethodCallExpr;
import com.github.javaparser.ast.expr.NameExpr;
import com.github.javaparser.ast.expr.ObjectCreationExpr;
import com.github.javaparser.ast.expr.StringLiteralExpr;
import com.github.javaparser.ast.expr.TextBlockLiteralExpr;
import com.github.javaparser.resolution.declarations.ResolvedMethodDeclaration;
import com.github.javaparser.symbolsolver.JavaSymbolSolver;
import com.github.javaparser.symbolsolver.resolution.typesolvers.CombinedTypeSolver;
import com.github.javaparser.symbolsolver.resolution.typesolvers.JavaParserTypeSolver;
import com.github.javaparser.symbolsolver.resolution.typesolvers.ReflectionTypeSolver;
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.TreeMap;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import java.util.stream.Stream;
import javax.xml.parsers.DocumentBuilderFactory;
import net.sf.jsqlparser.parser.CCJSqlParserUtil;
import net.sf.jsqlparser.statement.delete.Delete;
import net.sf.jsqlparser.statement.insert.Insert;
import net.sf.jsqlparser.statement.select.Select;
import net.sf.jsqlparser.statement.update.Update;
import net.sf.jsqlparser.util.TablesNamesFinder;
import org.w3c.dom.Element;
import org.w3c.dom.NodeList;

/** Reads the map of the claims program from its Java source, SQL strings and configuration. */
public final class MapReader {
    private final Path source;
    private final Path config;

    /** What one method does itself, before following its calls. */
    private static final class Method {
        String file;
        int line;
        String className;
        final List<CodeMap.Access> sql = new ArrayList<>();
        final List<Call> calls = new ArrayList<>();
    }

    private record Call(String target, String name, int line) {
    }

    private final Map<String, Method> methods = new LinkedHashMap<>();
    private final Map<String, String> classFiles = new TreeMap<>();
    private final Map<String, Set<Integer>> directoryUse = new TreeMap<>();
    private final Map<String, Integer> directoryBind = new TreeMap<>();
    private final Map<String, Set<Integer>> databaseUse = new TreeMap<>();
    private final Map<String, Set<Integer>> recursion = new TreeMap<>();
    private final List<CodeMap.NotRead> notRead = new ArrayList<>();

    private MapReader(Path home) {
        this.source = home.resolve("claims-app/src");
        this.config = home.resolve("claims-app/config");
    }

    public static CodeMap read(Path home) {
        try {
            return new MapReader(home).read();
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
    }

    private CodeMap read() throws IOException {
        parseSources();
        List<String> tables = tables();
        List<CodeMap.Entry> entries = entries();
        List<CodeMap.Access> access = new ArrayList<>();
        List<CodeMap.Check> checks = new ArrayList<>();
        Set<String> signInFiles = directoryUse.keySet();
        for (CodeMap.Entry entry : entries) {
            Set<String> seen = new LinkedHashSet<>();
            follow(entry.handler(), seen);
            for (String key : seen) {
                Method method = methods.get(key);
                for (CodeMap.Access a : method.sql) {
                    access.add(new CodeMap.Access(entry.handler(), a.table(), a.write(), a.file(), a.line()));
                }
                // A check is a call from another file into a class that talks to the directory.
                for (Call call : method.calls) {
                    Method target = methods.get(call.target());
                    if (target != null && signInFiles.contains(target.file) && !target.file.equals(method.file)) {
                        checks.add(new CodeMap.Check(entry.handler(), call.name(), method.file, call.line()));
                    }
                }
            }
        }
        for (Method method : methods.values()) {
            for (CodeMap.Access a : method.sql) {
                if (!tables.contains(a.table())) {
                    notRead.add(new CodeMap.NotRead(a.file(), a.line(), "table " + a.table() + " is not in the schema"));
                }
            }
        }
        List<CodeMap.Part> parts = parts(entries);
        Map<String, Set<String>> callers = new TreeMap<>();
        for (Method method : methods.values()) {
            for (Call call : method.calls) {
                Method target = methods.get(call.target());
                if (target != null && !target.file.equals(method.file)) {
                    callers.computeIfAbsent(target.file, k -> new LinkedHashSet<>()).add(method.file + ":" + call.line());
                }
            }
        }
        return new CodeMap(tables, parts, entries, access, checks, notRead, reachMarks(callers));
    }

    private void parseSources() throws IOException {
        CombinedTypeSolver solver = new CombinedTypeSolver(new ReflectionTypeSolver(), new JavaParserTypeSolver(source));
        JavaParser parser = new JavaParser(new ParserConfiguration()
                .setLanguageLevel(ParserConfiguration.LanguageLevel.JAVA_17)
                .setSymbolResolver(new JavaSymbolSolver(solver)));
        List<Path> files;
        try (Stream<Path> walk = Files.walk(source)) {
            files = walk.filter(p -> p.toString().endsWith(".java")).sorted().toList();
        }
        for (Path path : files) {
            String file = source.relativize(path).toString().replace('\\', '/');
            CompilationUnit unit = parser.parse(path).getResult()
                    .orElseThrow(() -> new IllegalStateException("cannot parse " + file));
            for (ClassOrInterfaceDeclaration type : unit.findAll(ClassOrInterfaceDeclaration.class)) {
                String name = type.getFullyQualifiedName().orElse(type.getNameAsString());
                classFiles.put(name, file);
                for (MethodDeclaration declaration : type.getMethods()) {
                    readMethod(file, name, declaration);
                }
            }
            for (var imported : unit.getImports()) {
                String name = imported.getNameAsString();
                int line = line(imported);
                if (name.startsWith("javax.naming")) {
                    directoryUse.computeIfAbsent(file, k -> new LinkedHashSet<>()).add(line);
                }
                if (name.startsWith("java.sql")) {
                    databaseUse.computeIfAbsent(file, k -> new LinkedHashSet<>()).add(line);
                }
            }
        }
    }

    private void readMethod(String file, String className, MethodDeclaration declaration) {
        String key = className + "#" + declaration.getNameAsString();
        Method method = methods.computeIfAbsent(key, k -> new Method());
        method.file = file;
        method.className = className;
        method.line = line(declaration);
        for (ObjectCreationExpr created : declaration.findAll(ObjectCreationExpr.class)) {
            if (created.getTypeAsString().contains("InitialDirContext")) {
                directoryUse.computeIfAbsent(file, k -> new LinkedHashSet<>()).add(line(created));
                directoryBind.put(file, line(created));
            }
        }
        for (MethodCallExpr call : declaration.findAll(MethodCallExpr.class)) {
            ResolvedMethodDeclaration resolved;
            try {
                resolved = call.resolve();
            } catch (RuntimeException e) {
                notRead.add(new CodeMap.NotRead(file, line(call), "call to " + call.getNameAsString() + " could not be resolved"));
                continue;
            }
            String owner = resolved.declaringType().getQualifiedName();
            String target = owner + "#" + resolved.getName();
            method.calls.add(new Call(target, resolved.getName(), line(call)));
            if (target.equals(key)) {
                recursion.computeIfAbsent(file, k -> new LinkedHashSet<>()).add(line(call));
            }
            if (owner.startsWith("javax.naming")) {
                directoryUse.computeIfAbsent(file, k -> new LinkedHashSet<>()).add(line(call));
            }
            if (owner.startsWith("java.sql")) {
                databaseUse.computeIfAbsent(file, k -> new LinkedHashSet<>()).add(line(call));
            }
            if (target.equals("java.lang.Class#forName")) {
                notRead.add(new CodeMap.NotRead(file, line(call), "a class is picked by name while the program runs"));
            }
            if ((resolved.getName().startsWith("prepare") || resolved.getName().startsWith("execute"))
                    && owner.startsWith("java.sql") && !call.getArguments().isEmpty()) {
                readSql(file, declaration, call.getArgument(0), line(call), method);
            }
        }
    }

    private void readSql(String file, MethodDeclaration scope, Expression argument, int line, Method method) {
        Optional<String> sql = constant(scope, argument, 0);
        if (sql.isEmpty()) {
            notRead.add(new CodeMap.NotRead(file, line, "SQL is put together while the program runs, so the table is unknown"));
            return;
        }
        try {
            net.sf.jsqlparser.statement.Statement statement = CCJSqlParserUtil.parse(sql.get());
            Set<String> found = new LinkedHashSet<>(new TablesNamesFinder<Void>().getTables(statement));
            String written = switch (statement) {
                case Insert insert -> insert.getTable().getName();
                case Update update -> update.getTable().getName();
                case Delete delete -> delete.getTable().getName();
                case Select select -> null;
                default -> null;
            };
            for (String table : found) {
                method.sql.add(new CodeMap.Access("", table.toLowerCase(), table.equals(written), file, line));
            }
        } catch (net.sf.jsqlparser.JSQLParserException e) {
            notRead.add(new CodeMap.NotRead(file, line, "SQL the parser cannot read"));
        }
    }

    /** The text of an expression, if it is fixed in the source. */
    private Optional<String> constant(MethodDeclaration scope, Expression e, int depth) {
        if (depth > 8) {
            return Optional.empty();
        }
        if (e instanceof StringLiteralExpr literal) {
            return Optional.of(literal.asString());
        }
        if (e instanceof TextBlockLiteralExpr block) {
            return Optional.of(block.asString());
        }
        if (e instanceof BinaryExpr plus && plus.getOperator() == BinaryExpr.Operator.PLUS) {
            Optional<String> left = constant(scope, plus.getLeft(), depth + 1);
            Optional<String> right = constant(scope, plus.getRight(), depth + 1);
            return left.isPresent() && right.isPresent() ? Optional.of(left.get() + right.get()) : Optional.empty();
        }
        if (e instanceof NameExpr name) {
            Optional<VariableDeclarator> local = scope.findAll(VariableDeclarator.class).stream()
                    .filter(v -> v.getNameAsString().equals(name.getNameAsString())).findFirst();
            if (local.isEmpty()) {
                local = scope.findCompilationUnit().flatMap(unit -> unit.findAll(VariableDeclarator.class).stream()
                        .filter(v -> v.getNameAsString().equals(name.getNameAsString())).findFirst());
            }
            return local.flatMap(VariableDeclarator::getInitializer).flatMap(i -> constant(scope, i, depth + 1));
        }
        return Optional.empty();
    }

    private void follow(String key, Set<String> seen) {
        Method method = methods.get(key);
        if (method == null || !seen.add(key)) {
            return;
        }
        for (Call call : method.calls) {
            follow(call.target(), seen);
        }
    }

    private List<String> tables() throws IOException {
        List<String> tables = new ArrayList<>();
        Matcher create = Pattern.compile("(?i)CREATE\\s+TABLE\\s+(\\w+)")
                .matcher(Files.readString(config.resolve("schema.sql")));
        while (create.find()) {
            tables.add(create.group(1).toLowerCase());
        }
        return tables;
    }

    private static List<Element> elements(Path file, String tag) {
        try {
            DocumentBuilderFactory factory = DocumentBuilderFactory.newInstance();
            factory.setFeature("http://apache.org/xml/features/disallow-doctype-decl", true);
            NodeList nodes = factory.newDocumentBuilder().parse(file.toFile()).getElementsByTagName(tag);
            List<Element> found = new ArrayList<>();
            for (int i = 0; i < nodes.getLength(); i++) {
                found.add((Element) nodes.item(i));
            }
            return found;
        } catch (javax.xml.parsers.ParserConfigurationException | org.xml.sax.SAXException | IOException e) {
            throw new IllegalStateException("cannot read " + file.getFileName(), e);
        }
    }

    private List<CodeMap.Entry> entries() {
        List<Element> declared = new ArrayList<>(elements(config.resolve("routes.xml"), "route"));
        declared.addAll(elements(config.resolve("jobs.xml"), "job"));
        List<CodeMap.Entry> entries = new ArrayList<>();
        for (Element e : declared) {
            String handler = e.getAttribute("handler");
            Method method = methods.get(handler);
            boolean job = e.getTagName().equals("job");
            if (method == null) {
                notRead.add(new CodeMap.NotRead("config/" + (job ? "jobs" : "routes") + ".xml", 1,
                        "no method found for " + handler));
                continue;
            }
            String part = method.className.substring(0, method.className.lastIndexOf('.'));
            entries.add(new CodeMap.Entry(handler, job ? "job" : "web", job ? "JOB" : e.getAttribute("method"),
                    job ? e.getAttribute("name") : e.getAttribute("path"), e.getAttribute("action"),
                    e.hasAttribute("amounts"), part, method.file, method.line));
        }
        return entries;
    }

    private List<CodeMap.Part> parts(List<CodeMap.Entry> entries) {
        Map<String, List<String>> files = new TreeMap<>();
        classFiles.forEach((name, file) -> files
                .computeIfAbsent(name.substring(0, name.lastIndexOf('.')), k -> new ArrayList<>()).add(file));
        Set<String> listed = new LinkedHashSet<>();
        for (Element e : elements(config.resolve("inventory.xml"), "part")) {
            listed.add(e.getAttribute("package"));
        }
        List<CodeMap.Part> parts = new ArrayList<>();
        files.forEach((id, list) -> parts.add(new CodeMap.Part(id, partName(id), listed.contains(id), list)));
        parts.sort(java.util.Comparator.comparingInt(p -> List.of("claims.web", "claims.feed", "claims.batch", "claims.common")
                .indexOf(p.id()) & 0xff));
        return parts;
    }

    private static String partName(String id) {
        return switch (id) {
            case "claims.web" -> "Web requests";
            case "claims.feed" -> "Partner feed";
            case "claims.batch" -> "Nightly job";
            case "claims.common" -> "Shared library";
            default -> id;
        };
    }

    private List<CodeMap.Mark> configMarks(String file, String pattern, String why) throws IOException {
        List<CodeMap.Mark> marks = new ArrayList<>();
        List<String> lines = Files.readAllLines(config.resolve(file));
        Pattern wanted = Pattern.compile(pattern);
        for (int i = 0; i < lines.size(); i++) {
            if (wanted.matcher(lines.get(i)).find()) {
                marks.add(new CodeMap.Mark("config/" + file, i + 1, why));
            }
        }
        return marks;
    }

    private Map<String, List<CodeMap.Mark>> reachMarks(Map<String, Set<String>> callers) throws IOException {
        List<CodeMap.Mark> ldap = new ArrayList<>();
        directoryUse.forEach((file, lines) -> {
            ldap.add(new CodeMap.Mark(file, directoryBind.getOrDefault(file, lines.iterator().next()), "talks to the directory"));
            recursion.getOrDefault(file, Set.of())
                    .forEach(line -> ldap.add(new CodeMap.Mark(file, line, "follows groups inside groups")));
            for (String call : callers.getOrDefault(file, Set.of())) {
                int colon = call.lastIndexOf(':');
                ldap.add(new CodeMap.Mark(call.substring(0, colon), Integer.parseInt(call.substring(colon + 1)),
                        "asks the sign-in class"));
            }
        });
        ldap.addAll(configMarks("app.properties", "^ldap\\.", "directory setting"));
        ldap.addAll(configMarks("limits.xml", "<limit ", "money limit tied to a group name"));
        ldap.addAll(configMarks("directory.ldif", "^member: cn=", "a group inside a group"));

        List<CodeMap.Mark> driver = new ArrayList<>();
        databaseUse.forEach((file, lines) -> {
            Set<Integer> statements = new LinkedHashSet<>();
            methods.values().stream().filter(m -> m.file.equals(file)).forEach(m -> m.sql.forEach(a -> statements.add(a.line())));
            notRead.stream().filter(n -> n.file().equals(file) && n.why().startsWith("SQL"))
                    .forEach(n -> statements.add(n.line()));
            if (statements.isEmpty()) {
                driver.add(new CodeMap.Mark(file, lines.iterator().next(), "uses the database library"));
            }
            statements.forEach(line -> driver.add(new CodeMap.Mark(file, line, "runs SQL through the driver")));
        });
        driver.addAll(configMarks("app.properties", "^db\\.", "database setting"));
        Map<String, List<CodeMap.Mark>> reach = new LinkedHashMap<>();
        reach.put("ldap", ldap);
        reach.put("driver", driver);
        return reach;
    }

    /** The line of the upgraded sign-in class that reads the group list from the token. */
    public static String tokenGroupsLine(Path home) {
        try {
            String file = "claims/common/Security.java";
            CompilationUnit unit = new JavaParser(new ParserConfiguration()
                    .setLanguageLevel(ParserConfiguration.LanguageLevel.JAVA_17))
                    .parse(home.resolve("claims-upgrade/src").resolve(file)).getResult().orElseThrow();
            return unit.findAll(MethodCallExpr.class).stream()
                    .filter(c -> c.getArguments().size() == 1 && c.getArgument(0) instanceof StringLiteralExpr l
                            && l.asString().equals("groups"))
                    .findFirst().map(c -> "upgrade/" + file + ":" + line(c)).orElse("");
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
    }

    private static int line(Node node) {
        return node.getBegin().map(p -> p.line).orElse(0);
    }
}
