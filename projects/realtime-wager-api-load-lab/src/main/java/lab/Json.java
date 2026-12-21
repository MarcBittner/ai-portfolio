package lab;

import java.util.HashMap;
import java.util.Map;

final class Json {
    private Json() {}

    static String esc(String s) {
        StringBuilder b = new StringBuilder("\"");
        for (int i = 0; i < s.length(); i++) {
            char c = s.charAt(i);
            switch (c) {
                case '"' -> b.append("\\\"");
                case '\\' -> b.append("\\\\");
                case '\n' -> b.append("\\n");
                default -> {
                    if (c < 0x20) b.append(String.format("\\u%04x", (int) c));
                    else b.append(c);
                }
            }
        }
        return b.append('"').toString();
    }

    /** Flat object of string/number/boolean values; anything nested is rejected. */
    static Map<String, String> parseFlat(String s) {
        Map<String, String> m = new HashMap<>();
        int[] i = {0};
        ws(s, i);
        expect(s, i, '{');
        ws(s, i);
        if (peek(s, i) == '}') return m;
        while (true) {
            ws(s, i);
            String k = str(s, i);
            ws(s, i);
            expect(s, i, ':');
            ws(s, i);
            char c = peek(s, i);
            String v;
            if (c == '"') v = str(s, i);
            else if (c == '{' || c == '[') throw new IllegalArgumentException("nested value");
            else {
                int st = i[0];
                while (i[0] < s.length() && ",}".indexOf(s.charAt(i[0])) < 0) i[0]++;
                v = s.substring(st, i[0]).trim();
                if (v.isEmpty()) throw new IllegalArgumentException("empty value");
            }
            m.put(k, v);
            ws(s, i);
            char d = peek(s, i);
            i[0]++;
            if (d == '}') return m;
            if (d != ',') throw new IllegalArgumentException("expected , or }");
        }
    }

    private static char peek(String s, int[] i) {
        if (i[0] >= s.length()) throw new IllegalArgumentException("unexpected end");
        return s.charAt(i[0]);
    }

    private static void ws(String s, int[] i) {
        while (i[0] < s.length() && Character.isWhitespace(s.charAt(i[0]))) i[0]++;
    }

    private static void expect(String s, int[] i, char c) {
        if (peek(s, i) != c) throw new IllegalArgumentException("expected " + c);
        i[0]++;
    }

    private static String str(String s, int[] i) {
        expect(s, i, '"');
        StringBuilder b = new StringBuilder();
        while (true) {
            char c = peek(s, i);
            i[0]++;
            if (c == '"') return b.toString();
            if (c == '\\') {
                char e = peek(s, i);
                i[0]++;
                switch (e) {
                    case 'n' -> b.append('\n');
                    case 't' -> b.append('\t');
                    case '"', '\\', '/' -> b.append(e);
                    default -> throw new IllegalArgumentException("bad escape");
                }
            } else b.append(c);
        }
    }
}
