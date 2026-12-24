package outagereview;

import java.io.IOException;
import java.io.PrintWriter;
import java.io.StringWriter;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.net.URISyntaxException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.List;
import java.util.Optional;

/** Runs every method marked {@link Test} in every class named *Test, each on a new instance, side by side. */
final class TestRunner {
    public static void main(String[] args) throws Exception {
        List<Optional<String>> results = testClasses().parallelStream()
                .flatMap(type -> Arrays.stream(type.getDeclaredMethods()))
                .filter(method -> method.isAnnotationPresent(Test.class))
                .map(TestRunner::run).toList();
        List<String> failures = results.stream().flatMap(Optional::stream).toList();
        failures.forEach(System.out::println);
        System.out.println(results.size() - failures.size() + " passed, " + failures.size() + " failed");
        // An empty run must not look like a good one.
        if (!failures.isEmpty() || results.isEmpty()) System.exit(1);
    }

    private static Optional<String> run(Method method) {
        try {
            var constructor = method.getDeclaringClass().getDeclaredConstructor();
            constructor.setAccessible(true);
            method.setAccessible(true);
            method.invoke(constructor.newInstance());
            return Optional.empty();
        } catch (InvocationTargetException e) {
            StringWriter trace = new StringWriter();
            e.getCause().printStackTrace(new PrintWriter(trace));
            return Optional.of("FAILED " + method.getDeclaringClass().getSimpleName() + "." + method.getName() + "\n" + trace);
        } catch (ReflectiveOperationException e) {
            throw new IllegalStateException(e);
        }
    }

    private static List<Class<?>> testClasses() throws IOException, URISyntaxException {
        Path root = Path.of(TestRunner.class.getProtectionDomain().getCodeSource().getLocation().toURI());
        try (var files = Files.walk(root)) {
            return files.map(p -> root.relativize(p).toString()).filter(p -> p.endsWith("Test.class") && !p.endsWith("/Test.class"))
                    .sorted().<Class<?>>map(p -> load(p.substring(0, p.length() - 6).replace('/', '.'))).toList();
        }
    }

    private static Class<?> load(String name) {
        try {
            return Class.forName(name);
        } catch (ClassNotFoundException e) {
            throw new IllegalStateException(e);
        }
    }

    private TestRunner() {}
}
