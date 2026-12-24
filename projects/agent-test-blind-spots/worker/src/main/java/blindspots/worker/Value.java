package blindspots.worker;

import java.lang.reflect.Constructor;
import java.lang.reflect.InvocationTargetException;
import java.math.BigDecimal;
import java.math.BigInteger;
import java.time.Duration;
import java.time.Instant;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.Collection;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.TreeMap;

/** A value that can be written as Java source and built again in another class loader. */
sealed interface Value {
    String java();

    Object make(Sandbox.Loader loader);

    void imports(Set<String> into);

    /** A value of the JDK that never changes, or null. */
    record Plain(Object object, String java, String type) implements Value {
        @Override
        public Object make(Sandbox.Loader loader) {
            return object;
        }

        @Override
        public void imports(Set<String> into) {
            if (type != null) {
                into.add(type);
            }
        }
    }

    record Constant(String className, String name) implements Value {
        @Override
        public String java() {
            return shortName(className) + "." + name;
        }

        @Override
        public Object make(Sandbox.Loader loader) {
            for (Object c : loader.find(className).getEnumConstants()) {
                if (((Enum<?>) c).name().equals(name)) {
                    return c;
                }
            }
            throw new IllegalStateException(name);
        }

        @Override
        public void imports(Set<String> into) {
        }
    }

    record Made(String className, List<String> parameterTypes, List<Value> arguments) implements Value {
        @Override
        public String java() {
            return "new " + shortName(className) + "(" + String.join(", ", arguments.stream().map(Value::java).toList()) + ")";
        }

        @Override
        public Object make(Sandbox.Loader loader) {
            for (Constructor<?> c : loader.find(className).getDeclaredConstructors()) {
                if (names(c.getParameterTypes()).equals(parameterTypes)) {
                    try {
                        c.setAccessible(true);
                        return c.newInstance(arguments.stream().map(a -> a.make(loader)).toArray());
                    } catch (InvocationTargetException e) {
                        throw new CannotMake();
                    } catch (ReflectiveOperationException e) {
                        throw new IllegalStateException(e);
                    }
                }
            }
            throw new CannotMake();
        }

        @Override
        public void imports(Set<String> into) {
            arguments.forEach(a -> a.imports(into));
        }
    }

    record Group(String factory, List<Value> items) implements Value {
        @Override
        public String java() {
            if (factory.equals("Optional.of") && items.isEmpty()) {
                return "Optional.empty()";
            }
            return factory + "(" + String.join(", ", items.stream().map(Value::java).toList()) + ")";
        }

        @Override
        public Object make(Sandbox.Loader loader) {
            Object[] made = items.stream().map(i -> i.make(loader)).toArray();
            return switch (factory) {
                case "List.of" -> List.of(made);
                case "Set.of" -> Set.of(made);
                case "Optional.of" -> made.length == 0 ? Optional.empty() : Optional.of(made[0]);
                default -> {
                    Map<Object, Object> map = new java.util.HashMap<>();
                    for (int i = 0; i < made.length; i += 2) {
                        map.put(made[i], made[i + 1]);
                    }
                    yield Map.copyOf(map);
                }
            };
        }

        @Override
        public void imports(Set<String> into) {
            into.add("java.util." + factory.substring(0, factory.indexOf('.')));
            items.forEach(i -> i.imports(into));
        }
    }

    /** The constructor refused these arguments. */
    final class CannotMake extends RuntimeException {
        CannotMake() {
            super(null, null, false, false);
        }
    }

    static List<String> names(Class<?>[] types) {
        return java.util.Arrays.stream(types).map(Class::getName).toList();
    }

    static String shortName(String className) {
        return className.substring(className.lastIndexOf('.') + 1).replace('$', '.');
    }

    /** null when the object cannot be written as source. */
    static Value of(Object o) {
        return of(o, 0);
    }

    private static Value of(Object o, int depth) {
        if (depth > 4) {
            return null;
        }
        if (o == null || o instanceof Integer || o instanceof Boolean) {
            return new Plain(o, String.valueOf(o), null);
        }
        if (o instanceof Long) {
            return new Plain(o, o + "L", null);
        }
        if (o instanceof Double d) {
            return new Plain(o, d.isNaN() ? "Double.NaN" : d.isInfinite() ? "Double." + (d > 0 ? "POSITIVE" : "NEGATIVE") + "_INFINITY" : o.toString(), null);
        }
        if (o instanceof Float f && !f.isNaN() && !f.isInfinite()) {
            return new Plain(o, o + "f", null);
        }
        if (o instanceof Short || o instanceof Byte) {
            return new Plain(o, "(" + (o instanceof Short ? "short" : "byte") + ") " + o, null);
        }
        if (o instanceof Character c) {
            return new Plain(o, c == '\'' ? "'\\''" : c == '"' ? "'\"'" : "'" + escape(c.toString()) + "'", null);
        }
        if (o instanceof String s) {
            return s.length() > 200 ? null : new Plain(o, '"' + escape(s) + '"', null);
        }
        if (o instanceof BigDecimal || o instanceof BigInteger) {
            return o.toString().length() > 60 ? null
                : new Plain(o, "new " + o.getClass().getSimpleName() + "(\"" + o + "\")", o.getClass().getName());
        }
        if (o instanceof Duration || o instanceof Instant || o instanceof LocalDate) {
            return new Plain(o, o.getClass().getSimpleName() + ".parse(\"" + o + "\")", o.getClass().getName());
        }
        if (o instanceof Enum<?> e) {
            boolean own = e.getDeclaringClass().getClassLoader() instanceof Sandbox.Loader;
            return own ? new Constant(e.getDeclaringClass().getName(), e.name())
                : new Plain(o, e.getDeclaringClass().getSimpleName() + "." + e.name(), e.getDeclaringClass().getName());
        }
        if (o instanceof Record && o.getClass().getClassLoader() instanceof Sandbox.Loader) {
            return record(o, depth);
        }
        if (o instanceof List<?> l) {
            return group("List.of", l, depth);
        }
        if (o instanceof Set<?> s) {
            return sorted(group("Set.of", s, depth));
        }
        if (o instanceof Optional<?> opt) {
            return group("Optional.of", opt.stream().toList(), depth);
        }
        if (o instanceof Map<?, ?> m && m.size() <= 10) {
            Map<String, List<Object>> byKey = new TreeMap<>();
            for (Map.Entry<?, ?> e : m.entrySet()) {
                if (e.getKey() == null || e.getValue() == null) {
                    return null;
                }
                byKey.put(String.valueOf(e.getKey()), List.of(e.getKey(), e.getValue()));
            }
            return group("Map.of", byKey.values().stream().flatMap(List::stream).toList(), depth);
        }
        return null;
    }

    private static Value sorted(Value group) {
        return group instanceof Group g ? new Group(g.factory(), g.items().stream()
            .sorted(java.util.Comparator.comparing(Value::java)).toList()) : null;
    }

    private static Value group(String factory, Collection<?> items, int depth) {
        List<Value> values = new ArrayList<>();
        for (Object item : items) {
            Value v = item == null ? null : of(item, depth + 1);
            if (v == null || values.size() >= 30) {
                return null;
            }
            values.add(v);
        }
        return new Group(factory, values);
    }

    private static Value record(Object o, int depth) {
        List<Value> values = new ArrayList<>();
        List<Class<?>> types = new ArrayList<>();
        for (var c : o.getClass().getRecordComponents()) {
            try {
                c.getAccessor().setAccessible(true);
                Value v = of(c.getAccessor().invoke(o), depth + 1);
                if (v == null) {
                    return null;
                }
                values.add(v);
                types.add(c.getType());
            } catch (ReflectiveOperationException e) {
                return null;
            }
        }
        return new Made(o.getClass().getName(), names(types.toArray(Class[]::new)), values);
    }

    private static String escape(String s) {
        StringBuilder out = new StringBuilder();
        for (char c : s.toCharArray()) {
            switch (c) {
                case '\n' -> out.append("\\n");
                case '\r' -> out.append("\\r");
                case '\t' -> out.append("\\t");
                case '"' -> out.append("\\\"");
                case '\\' -> out.append("\\\\");
                default -> out.append(c < 0x20 ? String.format("\\u%04x", (int) c) : String.valueOf(c));
            }
        }
        return out.toString();
    }
}
