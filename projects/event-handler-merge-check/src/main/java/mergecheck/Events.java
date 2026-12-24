package mergecheck;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/** Sample events, one flat JSON object on each line. */
final class Events {
    private static final Pattern FIELD = Pattern.compile("\\s*\"([^\"\\\\]{1,60})\"\\s*:\\s*(?:\"((?:[^\"\\\\]|\\\\[\"\\\\/nt])*)\"|(-?\\d+(?:\\.\\d+)?|true|false|null))\\s*(,|\\})");

    private Events() {
    }

    static List<Map<String, String>> read(String text) {
        var out = new ArrayList<Map<String, String>>();
        int n = 0;
        for (String raw : (text == null ? "" : text).split("\\R")) {
            n++;
            String line = raw.strip();
            if (line.isEmpty()) continue;
            if (line.length() > 2000) throw new Unsupported("Event line " + n + " is longer than 2,000 characters.");
            var event = new LinkedHashMap<String, String>();
            Matcher m = FIELD.matcher(line);
            int at = 1;
            boolean closed = false;
            while (line.startsWith("{") && !closed && m.find(at) && m.start() == at) {
                String value = m.group(2) != null ? m.group(2).replace("\\n", "\n").replace("\\t", "\t").replaceAll("\\\\([\"\\\\/])", "$1") : m.group(3).equals("null") ? null : m.group(3);
                event.put(m.group(1), value);
                at = m.end();
                closed = m.group(4).equals("}");
            }
            if (!closed || at != line.length()) throw new Unsupported("Event line " + n + " is not a flat JSON object, for example {\"orderId\":\"O-1\",\"quantity\":2}.");
            out.add(event);
        }
        if (out.isEmpty()) throw new Unsupported("Add at least one event.");
        if (out.size() > 3) throw new Unsupported("The bench takes up to 3 events.");
        return out;
    }

    static String key(Map<String, String> event) {
        return String.valueOf(event.values().iterator().next());
    }
}
