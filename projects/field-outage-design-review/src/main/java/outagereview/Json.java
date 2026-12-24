package outagereview;

import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.ParameterizedType;
import java.lang.reflect.RecordComponent;
import java.lang.reflect.Type;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/** Just enough JSON for this service: records, enums, lists, maps, texts, numbers and booleans. */
public final class Json {
    /** The text is not JSON, or not the shape that was asked for. */
    public static class BadJson extends RuntimeException {
        BadJson(String message) { super(message); }
    }

    private static final int MAX_DEPTH = 32;

    private final String s;
    private int i;

    private Json(String s) { this.s = s; }

    public static <T> T read(String text, Class<T> type) {
        Json j = new Json(text);
        Object tree = j.value(0);
        j.space();
        if (j.i < text.length()) throw j.bad("text after the end");
        return type.cast(bind(tree, type, "body"));
    }

    public static String write(Object o) {
        StringBuilder out = new StringBuilder();
        write(o, out);
        return out.toString();
    }

    private static Object bind(Object v, Type type, String at) {
        if (type instanceof ParameterizedType p) {
            Type[] args = p.getActualTypeArguments();
            if (v == null) return null;
            if (p.getRawType() == List.class && v instanceof List<?> list) {
                List<Object> out = new ArrayList<>();
                for (Object x : list) out.add(bind(x, args[0], at + "[" + out.size() + "]"));
                return out;
            }
            if (p.getRawType() == Map.class && v instanceof Map<?, ?> map) {
                Map<Object, Object> out = new LinkedHashMap<>();
                map.forEach((k, x) -> out.put(bind(k, args[0], at), bind(x, args[1], at + "." + k)));
                return out;
            }
            throw new BadJson(at + " has the wrong type");
        }
        Class<?> c = (Class<?>) type;
        if (c == int.class) {
            if (v instanceof Double d && d == Math.rint(d) && Math.abs(d) <= Integer.MAX_VALUE) return d.intValue();
            throw new BadJson(spoken(at) + " must be a whole number" + (v instanceof Double d && Math.abs(d) > Integer.MAX_VALUE ? " below 2,147,483,648." : "."));
        }
        if (c == double.class) {
            if (v instanceof Double) return v;
            throw new BadJson(spoken(at) + " must be a number.");
        }
        if (c == boolean.class) {
            if (v instanceof Boolean) return v;
            throw new BadJson(at + " must be true or false");
        }
        if (v == null) return null;
        if (c == String.class && v instanceof String) return v;
        if (c.isEnum() && v instanceof String name) {
            for (Object constant : c.getEnumConstants()) if (((Enum<?>) constant).name().equals(name)) return constant;
            throw new BadJson(at + ": " + name + " is not known");
        }
        if (c.isRecord() && v instanceof Map<?, ?> map) return record(c, map, at);
        throw new BadJson(at + " has the wrong type");
    }

    /** body.facts.launchFleet as the screen names it: Launch fleet. */
    private static String spoken(String at) {
        String words = at.substring(at.lastIndexOf('.') + 1).replaceAll("([A-Z])", " $1").toLowerCase(java.util.Locale.ROOT);
        return words.substring(0, 1).toUpperCase(java.util.Locale.ROOT) + words.substring(1);
    }

    private static Object record(Class<?> c, Map<?, ?> map, String at) {
        RecordComponent[] parts = c.getRecordComponents();
        Class<?>[] types = new Class<?>[parts.length];
        Object[] values = new Object[parts.length];
        for (int k = 0; k < parts.length; k++) {
            types[k] = parts[k].getType();
            values[k] = bind(map.get(parts[k].getName()), parts[k].getGenericType(), at + "." + parts[k].getName());
        }
        try {
            return c.getDeclaredConstructor(types).newInstance(values);
        } catch (InvocationTargetException e) {
            throw new BadJson(at + " is not valid");
        } catch (ReflectiveOperationException e) {
            throw new IllegalStateException(e);
        }
    }

    private static void write(Object o, StringBuilder out) {
        switch (o) {
            case null -> out.append("null");
            case String text -> quote(text, out);
            case Enum<?> e -> quote(e.name(), out);
            case Boolean b -> out.append(b);
            case Number n -> out.append(n);
            case Map<?, ?> map -> {
                out.append('{');
                String comma = "";
                for (Map.Entry<?, ?> e : map.entrySet()) {
                    out.append(comma);
                    quote(String.valueOf(e.getKey()), out);
                    out.append(':');
                    write(e.getValue(), out);
                    comma = ",";
                }
                out.append('}');
            }
            case Iterable<?> list -> {
                out.append('[');
                String comma = "";
                for (Object x : list) {
                    out.append(comma);
                    write(x, out);
                    comma = ",";
                }
                out.append(']');
            }
            case Record r -> {
                Map<String, Object> map = new LinkedHashMap<>();
                try {
                    for (RecordComponent c : r.getClass().getRecordComponents()) map.put(c.getName(), c.getAccessor().invoke(r));
                } catch (ReflectiveOperationException e) {
                    throw new IllegalStateException(e);
                }
                write(map, out);
            }
            default -> throw new IllegalArgumentException("No JSON form for " + o.getClass());
        }
    }

    private static void quote(String text, StringBuilder out) {
        out.append('"');
        for (int k = 0; k < text.length(); k++) {
            char c = text.charAt(k);
            switch (c) {
                case '"' -> out.append("\\\"");
                case '\\' -> out.append("\\\\");
                case '\n' -> out.append("\\n");
                default -> {
                    if (c < 0x20 || c == 0x2028 || c == 0x2029 || Character.isSurrogate(c)) out.append(String.format("\\u%04x", (int) c));
                    else out.append(c);
                }
            }
        }
        out.append('"');
    }

    private Object value(int depth) {
        if (depth > MAX_DEPTH) throw bad("nested too deeply");
        space();
        if (i >= s.length()) throw bad("ends too early");
        char c = s.charAt(i);
        if (c == '{') return object(depth);
        if (c == '[') return array(depth);
        if (c == '"') return text();
        if (word("true")) return true;
        if (word("false")) return false;
        if (word("null")) return null;
        int from = i;
        while (i < s.length() && "+-.eE0123456789".indexOf(s.charAt(i)) >= 0) i++;
        String number = s.substring(from, i);
        if (!number.matches("-?(0|[1-9]\\d*)(\\.\\d+)?([eE][+-]?\\d+)?")) throw bad("unexpected text");
        return Double.valueOf(number);
    }

    private Map<String, Object> object(int depth) {
        Map<String, Object> out = new LinkedHashMap<>();
        i++;
        if (next('}')) return out;
        do {
            space();
            if (i >= s.length() || s.charAt(i) != '"') throw bad("expected a name");
            String name = text();
            if (!next(':')) throw bad("expected :");
            out.put(name, value(depth + 1));
        } while (next(','));
        if (!next('}')) throw bad("expected }");
        return out;
    }

    private List<Object> array(int depth) {
        List<Object> out = new ArrayList<>();
        i++;
        if (next(']')) return out;
        do out.add(value(depth + 1)); while (next(','));
        if (!next(']')) throw bad("expected ]");
        return out;
    }

    private String text() {
        StringBuilder out = new StringBuilder();
        for (i++; i < s.length(); i++) {
            char c = s.charAt(i);
            if (c == '"') {
                i++;
                return out.toString();
            }
            if (c != '\\') {
                out.append(c);
                continue;
            }
            if (++i >= s.length()) break;
            char e = s.charAt(i);
            int simple = "\"\\/bfnrt".indexOf(e);
            if (simple >= 0) out.append("\"\\/\b\f\n\r\t".charAt(simple));
            else if (e == 'u' && i + 4 < s.length() && s.substring(i + 1, i + 5).matches("[0-9a-fA-F]{4}")) {
                out.append((char) Integer.parseInt(s.substring(i + 1, i + 5), 16));
                i += 4;
            } else throw bad("unknown escape");
        }
        throw bad("a text is never closed");
    }

    private boolean word(String w) {
        if (!s.startsWith(w, i)) return false;
        i += w.length();
        return true;
    }

    private boolean next(char c) {
        space();
        if (i < s.length() && s.charAt(i) == c) {
            i++;
            return true;
        }
        return false;
    }

    private void space() { while (i < s.length() && " \t\r\n".indexOf(s.charAt(i)) >= 0) i++; }

    private BadJson bad(String message) { return new BadJson("Not valid JSON at character " + i + ": " + message); }
}
