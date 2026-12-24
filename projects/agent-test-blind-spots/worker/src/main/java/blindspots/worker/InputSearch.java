package blindspots.worker;

import java.lang.reflect.Constructor;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Modifier;
import java.lang.reflect.ParameterizedType;
import java.lang.reflect.Type;
import java.math.BigDecimal;
import java.time.Duration;
import java.time.Instant;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Random;
import java.util.Set;
import java.util.TreeSet;
import java.util.function.Supplier;
import java.util.stream.Stream;

/**
 * Looks for a call on which the code and a wrong version of it answer differently. It starts from the calls the
 * tests really made and changes one argument, then two, using the constants in the sources and their neighbours.
 */
final class InputSearch {
    record Found(Report.Gap gap, int tried) {}

    /** receiver is null for a static method. */
    private record Target(Method method, List<Value> receivers, List<List<Value>> seeds, List<List<Value>> pools) {}

    private static final int MOST_CALLS = 6000;
    private static final long MOST_NANOS = 1_200_000_000L;
    private static final int POOL = 48;
    /** Code whose answers depend on earlier calls would otherwise be confirmed again and again. */
    private static final int MOST_DOUBTS = 25;

    private final Supplier<Sandbox.Loader> freshCode;
    private final Sandbox.Loader code;
    private final WrongVersions.Constants constants;
    private final Map<String, List<Object[]>> calls;
    private final List<Target> targets = new ArrayList<>();
    /** An outcome with the classes its source text needs imported. */
    private record Answer(Report.Outcome outcome, Set<String> imports) {}

    private static final Answer UNCLEAR = new Answer(new Report.Outcome("unclear", ""), Set.of());
    private final Map<String, Answer> known = new HashMap<>();

    InputSearch(Supplier<Sandbox.Loader> freshCode, Set<String> classNames, WrongVersions.Constants constants, Map<String, List<Object[]>> calls) {
        this.freshCode = freshCode;
        this.code = freshCode.get();
        this.constants = constants;
        this.calls = calls;
        for (String name : classNames) {
            Class<?> type = code.find(name);
            if (type.isInterface() || type.isAnonymousClass() || type.isLocalClass() || Modifier.isPrivate(type.getModifiers())) {
                continue;
            }
            for (Method m : type.getDeclaredMethods()) {
                boolean enumHelper = type.isEnum() && Modifier.isStatic(m.getModifiers()) && m.getName().matches("values|valueOf");
                if (!Modifier.isPrivate(m.getModifiers()) && !Modifier.isAbstract(m.getModifiers()) && !m.isSynthetic() && !enumHelper) {
                    addTarget(type, m);
                }
            }
        }
        // Methods the tests already call come first: a gap there is the easiest one to read.
        targets.sort((a, b) -> Boolean.compare(a.seeds.isEmpty(), b.seeds.isEmpty()));
    }

    Found search(Supplier<Sandbox.Loader> freshOther) {
        Sandbox.Loader other = freshOther.get();
        int doubts = 0;
        long end = System.nanoTime() + MOST_NANOS;
        int[] tried = {0};
        for (Target t : targets) {
            for (Value receiver : t.receivers) {
                for (List<Value> arguments : (Iterable<List<Value>>) candidates(t)::iterator) {
                    if (tried[0] >= MOST_CALLS || System.nanoTime() > end) {
                        return new Found(null, tried[0]);
                    }
                    tried[0]++;
                    if (!differs(t.method, receiver, arguments, other)) {
                        continue;
                    }
                    // The classes above have already answered many calls. A new test starts with none, so ask again that way.
                    Report.Gap gap = gap(t.method, receiver, arguments, freshOther.get());
                    if (gap != null || ++doubts >= MOST_DOUBTS) {
                        return new Found(gap, tried[0]);
                    }
                }
            }
        }
        return new Found(null, tried[0]);
    }

    private boolean differs(Method method, Value receiver, List<Value> arguments, Sandbox.Loader other) {
        Answer right = known.computeIfAbsent(text(method, receiver, arguments), k -> answer(code, method, receiver, arguments));
        if (right == UNCLEAR) {
            return false;
        }
        Answer wrong = answer(other, method, receiver, arguments);
        return wrong != UNCLEAR && !wrong.outcome.equals(right.outcome);
    }

    private static String text(Method method, Value receiver, List<Value> arguments) {
        String target = receiver == null ? Value.shortName(method.getDeclaringClass().getName()) : receiver.java();
        return target + "." + method.getName() + "(" + String.join(", ", arguments.stream().map(Value::java).toList()) + ")";
    }

    private Report.Gap gap(Method method, Value receiver, List<Value> arguments, Sandbox.Loader other) {
        Answer right = answer(freshCode.get(), method, receiver, arguments);
        Answer wrong = answer(other, method, receiver, arguments);
        if (right == UNCLEAR || wrong == UNCLEAR || wrong.outcome.equals(right.outcome)) {
            return null;
        }
        List<Report.Param> params = new ArrayList<>();
        for (int i = 0; i < arguments.size(); i++) {
            params.add(new Report.Param(method.getParameters()[i].getName(), arguments.get(i).java()));
        }
        Set<String> imports = new TreeSet<>(right.imports);
        imports.addAll(wrong.imports);
        Stream.concat(receiver == null ? Stream.empty() : Stream.of(receiver), arguments.stream()).forEach(v -> v.imports(imports));
        return new Report.Gap(text(method, receiver, arguments), method.getName(), params, right.outcome, wrong.outcome, imports);
    }

    private static Answer answer(Sandbox.Loader loader, Method method, Value receiver, List<Value> arguments) {
        Meter.allow(Meter.CALL_STEPS);
        try {
            Method m = same(loader.find(method.getDeclaringClass().getName()), method);
            m.setAccessible(true);
            Object result = m.invoke(receiver == null ? null : receiver.make(loader), arguments.stream().map(a -> a.make(loader)).toArray());
            if (m.getReturnType() == void.class) {
                return new Answer(new Report.Outcome("returns", ""), Set.of());
            }
            Value value = Value.of(result);
            Set<String> imports = new TreeSet<>();
            if (value == null) {
                return UNCLEAR;
            }
            value.imports(imports);
            return new Answer(new Report.Outcome("returns", value.java()), imports);
        } catch (InvocationTargetException e) {
            Class<?> thrown = e.getCause().getClass();
            boolean own = thrown.getClassLoader() == loader;
            // StackOverflowError and the step limit say nothing a test could pin.
            if (!Exception.class.isAssignableFrom(thrown) || !own && !Modifier.isPublic(thrown.getModifiers())) {
                return UNCLEAR;
            }
            return new Answer(new Report.Outcome("throws", Value.shortName(thrown.getName())),
                own || thrown.getPackageName().equals("java.lang") ? Set.of() : Set.of(thrown.getName()));
        } catch (Value.CannotMake | Meter.StepLimit | ReflectiveOperationException e) {
            return UNCLEAR;
        }
    }

    private static Method same(Class<?> type, Method wanted) {
        for (Method m : type.getDeclaredMethods()) {
            if (m.getName().equals(wanted.getName()) && !m.isSynthetic()
                && Value.names(m.getParameterTypes()).equals(Value.names(wanted.getParameterTypes()))) {
                return m;
            }
        }
        throw new IllegalStateException(wanted.toString());
    }

    private void addTarget(Class<?> type, Method m) {
        List<Value> receivers = Modifier.isStatic(m.getModifiers()) ? Arrays.asList((Value) null) : receivers(type);
        List<List<Value>> pools = pools(m.getGenericParameterTypes(), 0);
        if (pools != null && !receivers.isEmpty()) {
            String key = type.getName() + "." + m.getName() + org.objectweb.asm.Type.getMethodDescriptor(m);
            targets.add(new Target(m, receivers, seeds(key), pools));
        }
    }

    private List<List<Value>> seeds(String key) {
        Map<String, List<Value>> seeds = new LinkedHashMap<>();
        for (Object[] arguments : calls.getOrDefault(key, List.of())) {
            List<Value> values = new ArrayList<>();
            for (Object a : arguments) {
                values.add(Value.of(a));
            }
            if (!values.contains(null)) {
                seeds.putIfAbsent(values.toString(), values);
            }
        }
        return new ArrayList<>(seeds.values());
    }

    private List<Value> receivers(Class<?> type) {
        List<Value> made = new ArrayList<>();
        if (type.isEnum()) {
            for (Object c : type.getEnumConstants()) {
                made.add(Value.of(c));
            }
            return made;
        }
        if (Modifier.isAbstract(type.getModifiers()) || type.isMemberClass() && !Modifier.isStatic(type.getModifiers())) {
            return made;
        }
        for (Constructor<?> c : type.getDeclaredConstructors()) {
            if (Modifier.isPrivate(c.getModifiers())) {
                continue;
            }
            List<String> names = Value.names(c.getParameterTypes());
            String key = type.getName() + ".<init>" + org.objectweb.asm.Type.getConstructorDescriptor(c);
            for (List<Value> seed : seeds(key)) {
                made.add(new Value.Made(type.getName(), names, seed));
            }
            List<List<Value>> pools = pools(c.getGenericParameterTypes(), 1);
            if (made.isEmpty() && pools != null) {
                for (int i = 0; i < 3 && pools.stream().allMatch(p -> !p.isEmpty()); i++) {
                    int at = i;
                    made.add(new Value.Made(type.getName(), names, pools.stream().map(p -> p.get(at % p.size())).toList()));
                }
            }
        }
        return made.size() > 6 ? made.subList(0, 6) : made;
    }

    private static Stream<List<Value>> candidates(Target t) {
        if (t.pools.isEmpty()) {
            return Stream.of(List.of());
        }
        if (t.pools.stream().anyMatch(List::isEmpty)) {
            return Stream.empty();
        }
        List<List<Value>> seeds = t.seeds.isEmpty() ? List.of(t.pools.stream().map(p -> p.get(0)).toList()) : t.seeds;
        Stream<List<Value>> one = seeds.stream().flatMap(s -> changeOne(s, t.pools, POOL, 0));
        Stream<List<Value>> two = seeds.stream().limit(6)
            .flatMap(s -> indexes(s).flatMap(i -> t.pools.get(i).stream().limit(14).map(v -> with(s, i, v))
                .flatMap(changed -> changeOne(changed, t.pools, 14, i + 1))));
        Random random = new Random(1);
        Stream<List<Value>> mixed = Stream.generate(() -> t.pools.stream().map(p -> p.get(random.nextInt(p.size()))).toList()).limit(1500);
        return Stream.of(seeds.stream(), one, two, mixed).flatMap(s -> s);
    }

    private static Stream<Integer> indexes(List<Value> list) {
        return java.util.stream.IntStream.range(0, list.size()).boxed();
    }

    private static Stream<List<Value>> changeOne(List<Value> seed, List<List<Value>> pools, int most, int from) {
        return indexes(seed).skip(from).flatMap(i -> pools.get(i).stream().limit(most).map(v -> with(seed, i, v)));
    }

    private static List<Value> with(List<Value> list, int index, Value value) {
        List<Value> copy = new ArrayList<>(list);
        copy.set(index, value);
        return copy;
    }

    /** null when a parameter has a type the search cannot build. */
    private List<List<Value>> pools(Type[] types, int depth) {
        List<List<Value>> pools = new ArrayList<>();
        for (Type t : types) {
            Set<Value> pool = new LinkedHashSet<>();
            for (Object o : objects(t, depth)) {
                Value v = o instanceof Value ready ? ready : Value.of(o);
                if (v != null) {
                    pool.add(v);
                }
            }
            if (pool.isEmpty()) {
                return null;
            }
            pools.add(pool.stream().limit(POOL).toList());
        }
        return pools;
    }

    /** Values to try for one type, as JDK objects, enum constants or ready Values. Empty when the type is unknown. */
    private List<?> objects(Type type, int depth) {
        if (type instanceof ParameterizedType p && p.getActualTypeArguments().length == 1) {
            String factory = Map.of("java.util.List", "List.of", "java.util.Collection", "List.of", "java.lang.Iterable", "List.of",
                "java.util.Set", "Set.of", "java.util.Optional", "Optional.of").get(p.getRawType().getTypeName());
            List<List<Value>> items = factory == null || depth > 2 ? null : pools(p.getActualTypeArguments(), depth + 1);
            return items == null ? List.of() : groups(factory, items.get(0));
        }
        if (type == int.class || type == Integer.class) {
            return numbers().filter(n -> n == n.intValue()).map(Long::intValue).toList();
        }
        if (type == long.class || type == Long.class) {
            return numbers().toList();
        }
        if (type == short.class || type == Short.class) {
            return numbers().filter(n -> n == n.shortValue()).map(Long::shortValue).toList();
        }
        if (type == double.class || type == Double.class) {
            return decimals().map(BigDecimal::doubleValue).toList();
        }
        if (type == boolean.class || type == Boolean.class) {
            return List.of(true, false);
        }
        if (type == String.class) {
            return Stream.concat(constants.strings().stream(), Stream.of("", "a", "A")).toList();
        }
        if (type == char.class || type == Character.class) {
            return Stream.concat(constants.strings().stream().flatMap(s -> s.chars().mapToObj(c -> (char) c)), Stream.of('a', '0', ' ')).toList();
        }
        if (type == BigDecimal.class) {
            return decimals().toList();
        }
        if (type == Duration.class) {
            return numbers().filter(n -> n >= 0 && n <= 1_000_000)
                .flatMap(n -> Stream.of(Duration.ofSeconds(n), Duration.ofMinutes(n), Duration.ofMillis(n))).toList();
        }
        if (type == LocalDate.class) {
            return dates().flatMap(d -> Stream.of(d, d.minusDays(1), d.plusDays(1))).toList();
        }
        if (type == Instant.class) {
            Instant fallback = Instant.parse("2026-01-01T00:00:00Z");
            List<Instant> found = constants.strings().stream().filter(s -> s.matches("\\d{4}-\\d\\d-\\d\\dT\\d\\d:\\d\\d(:\\d\\d)?Z"))
                .map(Instant::parse).toList();
            return Stream.concat(found.stream(), Stream.of(fallback)).flatMap(i -> Stream.of(i, i.minusSeconds(1), i.plusSeconds(1))).toList();
        }
        if (type instanceof Class<?> c && c.isEnum()) {
            return Arrays.asList(c.getEnumConstants());
        }
        if (type instanceof Class<?> c && c.isRecord() && c.getClassLoader() == code && depth <= 2) {
            return records(c, depth);
        }
        return List.of();
    }

    private Stream<Long> numbers() {
        return Stream.of(constants.numbers().stream(), constants.numbers().stream().flatMap(n -> Stream.of(n + 1, n - 1)),
            Stream.of(0L, 1L, 2L)).flatMap(s -> s).distinct();
    }

    private Stream<BigDecimal> decimals() {
        return Stream.of(constants.decimals().stream(), constants.decimals().stream().flatMap(d -> Stream.of(d.add(d.ulp()), d.subtract(d.ulp()))),
            Stream.of(BigDecimal.ZERO, BigDecimal.ONE, new BigDecimal("0.01"))).flatMap(s -> s).distinct();
    }

    private Stream<LocalDate> dates() {
        Stream<LocalDate> written = constants.strings().stream().filter(s -> s.matches("\\d{4}-(0\\d|1[0-2])-([01]\\d|2[0-8])"))
            .map(LocalDate::parse);
        List<Long> n = new ArrayList<>(constants.numbers());
        // LocalDate.of(2026, 3, 31) leaves its parts next to each other in the list of constants.
        Stream<LocalDate> years = n.stream().filter(y -> y >= 1990 && y <= 2100).map(y -> LocalDate.of(y.intValue(), 1, 31));
        return Stream.of(written, years, Stream.of(LocalDate.of(2026, 1, 31))).flatMap(s -> s);
    }

    private static List<Value> groups(String factory, List<Value> items) {
        List<Value> made = new ArrayList<>();
        for (Value v : items) {
            made.add(new Value.Group(factory, List.of(v)));
        }
        if (made.size() > 16) {
            made = new ArrayList<>(made.subList(0, 16));
        }
        made.add(0, new Value.Group(factory, List.of()));
        if (!factory.equals("Optional.of")) {
            for (int i = 0; i + 2 < Math.min(items.size(), 12); i++) {
                made.add(new Value.Group(factory, List.of(items.get(i), items.get(i + 1))));
                made.add(new Value.Group(factory, List.of(items.get(i + 2), items.get(i), items.get(i + 1))));
            }
        }
        return made;
    }

    private List<Value> records(Class<?> type, int depth) {
        Type[] parts = Arrays.stream(type.getRecordComponents()).map(c -> c.getGenericType()).toArray(Type[]::new);
        List<String> names = Value.names(Arrays.stream(type.getRecordComponents()).map(c -> c.getType()).toArray(Class[]::new));
        List<List<Value>> pools = pools(parts, depth + 1);
        if (pools == null) {
            return List.of();
        }
        // Records the tests built come first, then those with one field changed.
        List<List<Value>> seeds = seeds(type.getName() + ".<init>" + org.objectweb.asm.Type.getMethodDescriptor(
            org.objectweb.asm.Type.VOID_TYPE, Arrays.stream(type.getRecordComponents())
                .map(c -> org.objectweb.asm.Type.getType(c.getType())).toArray(org.objectweb.asm.Type[]::new)));
        if (seeds.isEmpty()) {
            seeds = List.of(pools.stream().map(p -> p.get(0)).toList());
        }
        int share = Math.max(4, POOL / Math.max(1, seeds.size() * parts.length));
        return Stream.concat(seeds.stream(), seeds.stream().flatMap(s -> changeOne(s, pools, share, 0)))
            .<Value>map(a -> new Value.Made(type.getName(), names, a)).toList();
    }
}
