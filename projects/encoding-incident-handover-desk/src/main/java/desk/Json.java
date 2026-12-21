package desk;

import java.util.Collection;
import java.util.Map;

final class Json {
    private Json() {}

    static String of(Object o) {
        if (o == null) return "null";
        if (o instanceof String s) return quote(s);
        if (o instanceof Number || o instanceof Boolean) return o.toString();
        if (o instanceof Enum<?> e) return quote(e.name());
        if (o instanceof Map<?, ?> m) {
            StringBuilder sb = new StringBuilder("{");
            for (Map.Entry<?, ?> e : m.entrySet()) {
                if (sb.length() > 1) sb.append(',');
                sb.append(quote(String.valueOf(e.getKey()))).append(':').append(of(e.getValue()));
            }
            return sb.append('}').toString();
        }
        if (o instanceof Collection<?> c) {
            StringBuilder sb = new StringBuilder("[");
            for (Object x : c) {
                if (sb.length() > 1) sb.append(',');
                sb.append(of(x));
            }
            return sb.append(']').toString();
        }
        if (o instanceof Record r) {
            java.util.LinkedHashMap<String, Object> m = new java.util.LinkedHashMap<>();
            try {
                for (var c : r.getClass().getRecordComponents()) m.put(c.getName(), c.getAccessor().invoke(r));
            } catch (ReflectiveOperationException ex) {
                throw new IllegalStateException(ex);
            }
            return of(m);
        }
        return quote(o.toString());
    }

    static String quote(String s) {
        StringBuilder sb = new StringBuilder("\"");
        for (char c : s.toCharArray()) {
            switch (c) {
                case '"' -> sb.append("\\\"");
                case '\\' -> sb.append("\\\\");
                case '\n' -> sb.append("\\n");
                case '\r' -> sb.append("\\r");
                case '\t' -> sb.append("\\t");
                default -> sb.append(c < 0x20 ? String.format("\\u%04x", (int) c) : String.valueOf(c));
            }
        }
        return sb.append('"').toString();
    }
}
