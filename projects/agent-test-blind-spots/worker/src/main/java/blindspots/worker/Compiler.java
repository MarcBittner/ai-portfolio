package blindspots.worker;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.OutputStream;
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.TreeMap;
import java.util.stream.Collectors;
import javax.tools.Diagnostic;
import javax.tools.DiagnosticCollector;
import javax.tools.FileObject;
import javax.tools.ForwardingJavaFileManager;
import javax.tools.JavaCompiler;
import javax.tools.JavaFileManager;
import javax.tools.JavaFileObject;
import javax.tools.SimpleJavaFileObject;
import javax.tools.StandardJavaFileManager;
import javax.tools.ToolProvider;

/** Runs javac in memory. Annotation processors are off, so compiling never runs a visitor's code. */
final class Compiler {
    static final String CODE = "code";
    static final String TESTS = "tests";
    private static final JavaCompiler JAVAC = ToolProvider.getSystemJavaCompiler();
    private static final StandardJavaFileManager FILES =
        JAVAC.getStandardFileManager(null, Locale.ENGLISH, StandardCharsets.UTF_8);
    private static final List<String> OPTIONS = List.of("-proc:none", "-nowarn", "-parameters", "-g:source,lines",
        "-classpath", Arrays.stream(System.getProperty("java.class.path").split(File.pathSeparator))
            .filter(p -> p.matches(".*(junit-jupiter-(api|params)|opentest4j|apiguardian-api)[^/\\\\]*\\.jar"))
            .collect(Collectors.joining(File.pathSeparator)));

    private Compiler() {}

    record Source(String where, String text) {}

    /** Class name to bytes, split by the source they came from; or the first error. */
    record Result(Map<String, byte[]> code, Map<String, byte[]> tests, Report.Problem error) {}

    static final class Input extends SimpleJavaFileObject {
        final String where;
        private final String text;

        Input(Source source) {
            super(URI.create("string:///" + source.where() + ".java"), Kind.SOURCE);
            this.where = source.where();
            this.text = source.text();
        }

        @Override
        public CharSequence getCharContent(boolean ignoreEncodingErrors) {
            return text;
        }

        @Override
        public boolean isNameCompatible(String simpleName, Kind kind) {
            return kind == Kind.SOURCE;
        }
    }

    static JavaCompiler.CompilationTask task(JavaFileManager files, DiagnosticCollector<JavaFileObject> errors, List<Input> inputs) {
        return JAVAC.getTask(null, files == null ? FILES : files, errors, OPTIONS, null, inputs);
    }

    static Result compile(Source... sources) {
        Map<String, Map<String, ByteArrayOutputStream>> out = Map.of(CODE, new TreeMap<>(), TESTS, new TreeMap<>());
        JavaFileManager memory = new ForwardingJavaFileManager<JavaFileManager>(FILES) {
            @Override
            public JavaFileObject getJavaFileForOutput(Location l, String name, JavaFileObject.Kind kind, FileObject from) {
                ByteArrayOutputStream bytes = new ByteArrayOutputStream();
                out.get(((Input) from).where).put(name, bytes);
                return new SimpleJavaFileObject(URI.create("mem:///" + name.replace('.', '/') + ".class"), kind) {
                    @Override
                    public OutputStream openOutputStream() {
                        return bytes;
                    }
                };
            }
        };
        DiagnosticCollector<JavaFileObject> errors = new DiagnosticCollector<>();
        List<Input> inputs = new ArrayList<>();
        for (Source s : sources) {
            inputs.add(new Input(s));
        }
        boolean ok = task(memory, errors, inputs).call();
        return new Result(bytes(out.get(CODE)), bytes(out.get(TESTS)), ok ? null : firstError(errors));
    }

    static Report.Problem firstError(DiagnosticCollector<JavaFileObject> errors) {
        for (Diagnostic<? extends JavaFileObject> d : errors.getDiagnostics()) {
            if (d.getKind() == Diagnostic.Kind.ERROR) {
                String where = d.getSource() instanceof Input in ? in.where : CODE;
                String message = d.getMessage(Locale.ENGLISH).lines().map(String::strip).collect(Collectors.joining("; "));
                return new Report.Problem(where, (int) Math.max(0, d.getLineNumber()), message);
            }
        }
        return new Report.Problem(CODE, 0, "The Java compiler gave up on this input. It may be nested too deeply.");
    }

    private static Map<String, byte[]> bytes(Map<String, ByteArrayOutputStream> out) {
        Map<String, byte[]> map = new TreeMap<>();
        out.forEach((k, v) -> map.put(k, v.toByteArray()));
        return map;
    }
}
