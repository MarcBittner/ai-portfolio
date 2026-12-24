package blindspots.server;

import java.util.ArrayList;
import java.util.List;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/** Adds one test to a test class: the call that showed the gap, with the answer a person chose. */
final class TestWriter {
    private static final Pattern IMPORT = Pattern.compile("(?m)^\\s*import\\s+[^;]+;[^\\n]*\\n?");
    private static final Pattern PACKAGE = Pattern.compile("(?m)^\\s*package\\s+[^;]+;[^\\n]*\\n?");
    private static final String ASSERTIONS = "static org.junit.jupiter.api.Assertions.";

    private TestWriter() {}

    static String add(String tests, String method, String call, String kind, String expected, List<String> imports) {
        int last = tests.lastIndexOf('}');
        if (last < 0) {
            throw new Refusal(422, "The tests have no class to add a test to.");
        }
        int number = 1;
        while (tests.contains(" " + method + "Case" + number + "(")) {
            number++;
        }
        String assertion;
        String line;
        if (kind.equals("throws")) {
            assertion = "assertThrows";
            line = "assertThrows(" + expected + ".class, () -> " + call + ");";
        } else if (expected.isEmpty()) {
            assertion = "assertDoesNotThrow";
            line = "assertDoesNotThrow(() -> " + call + ");";
        } else {
            assertion = "assertEquals";
            line = "assertEquals(" + expected + ", " + call + ");";
        }
        String body = tests.substring(0, last).stripTrailing() + "\n\n    @Test\n    void " + method + "Case" + number + "() {\n        "
            + line + "\n    }\n" + tests.substring(last);
        List<String> needed = new ArrayList<>(List.of(ASSERTIONS + assertion, "org.junit.jupiter.api.Test"));
        needed.addAll(imports);
        return withImports(body, needed);
    }

    private static String withImports(String source, List<String> needed) {
        StringBuilder missing = new StringBuilder();
        for (String name : needed) {
            String group = name.substring(0, name.lastIndexOf('.'));
            if (!source.contains("import " + name + ";") && !source.contains("import " + group + ".*;")) {
                missing.append("import ").append(name).append(";\n");
            }
        }
        int at = 0;
        for (Pattern p : List.of(PACKAGE, IMPORT)) {
            Matcher m = p.matcher(source);
            while (m.find()) {
                at = Math.max(at, m.end());
            }
        }
        return source.substring(0, at) + missing + source.substring(at);
    }
}
