package blindspots.worker;

import java.lang.reflect.RecordComponent;
import java.util.Collection;

/** Writes records, collections and plain values as JSON, so the worker needs no JSON library. */
final class Json {
    private Json() {}

    static String of(Object value) {
        StringBuilder out = new StringBuilder();
        write(value, out);
        return out.toString();
    }

    private static void write(Object value, StringBuilder out) {
        if (value == null || value instanceof Number || value instanceof Boolean) {
            out.append(value);
        } else if (value instanceof Collection<?> items) {
            String gap = "[";
            for (Object item : items) {
                out.append(gap);
                write(item, out);
                gap = ",";
            }
            out.append(items.isEmpty() ? "[]" : "]");
        } else if (value instanceof Record) {
            String gap = "{";
            for (RecordComponent c : value.getClass().getRecordComponents()) {
                out.append(gap).append('"').append(c.getName()).append("\":");
                try {
                    write(c.getAccessor().invoke(value), out);
                } catch (ReflectiveOperationException e) {
                    throw new IllegalStateException(e);
                }
                gap = ",";
            }
            out.append('}');
        } else {
            quote(value.toString(), out);
        }
    }

    private static void quote(String text, StringBuilder out) {
        out.append('"');
        for (int i = 0; i < text.length(); i++) {
            char c = text.charAt(i);
            if (c == '"' || c == '\\') {
                out.append('\\').append(c);
            } else if (c < 0x20 || c > 0x7e) {
                out.append(String.format("\\u%04x", (int) c));
            } else {
                out.append(c);
            }
        }
        out.append('"');
    }
}
