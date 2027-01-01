package demo.flow.engine;

import java.util.LinkedHashMap;
import java.util.Map;

/** The plain "name=value" lines the made-up back-end systems hand over and take back. */
public final class Records {

    private Records() {
    }

    public static Map<String, String> parse(String text) {
        Map<String, String> fields = new LinkedHashMap<>();
        for (String line : text.split("\n")) {
            int equals = line.indexOf('=');
            if (equals > 0) {
                fields.put(line.substring(0, equals), line.substring(equals + 1).strip());
            }
        }
        return fields;
    }

    public static String format(Map<String, String> fields) {
        StringBuilder out = new StringBuilder();
        fields.forEach((name, value) -> out.append(name).append('=').append(value).append('\n'));
        return out.toString();
    }
}
