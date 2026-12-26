package bench;

import com.github.javaparser.ast.body.MethodDeclaration;
import com.github.javaparser.ast.expr.*;
import com.github.javaparser.ast.stmt.*;
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.sql.Timestamp;
import java.time.Instant;
import java.time.LocalDateTime;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.NoSuchElementException;
import java.util.Objects;

/** Walks the Java of the listener step by step, so that a check can stop it anywhere. It knows a part of Java and says so for the rest. */
class Interpreter {
    record Event(Map<String, Object> fields) { }

    record Future(String failed) { }

    private static final class Return extends RuntimeException {
        final transient Object value;

        Return(Object value) {
            super(null, null, false, false);
            this.value = value;
        }
    }

    private static final class Jump extends RuntimeException {
        final boolean leave;

        Jump(boolean leave) {
            super(null, null, false, false);
            this.leave = leave;
        }
    }

    private static final class Scope {
        final Map<String, Object> vars = new HashMap<>();
        final Scope outer;

        Scope(Scope outer) {
            this.outer = outer;
        }

        Scope holding(String name) {
            for (Scope s = this; s != null; s = s.outer) {
                if (s.vars.containsKey(name)) {
                    return s;
                }
            }
            return null;
        }
    }

    private static final int MAX_STEPS = 3000;
    /** The clock stands still, so that a story can be repeated. */
    private static final Instant NOW = Instant.parse("2026-01-01T00:00:00Z");
    private final Handler handler;
    private final Effects out;
    private final String message;
    private int steps;
    private int calls;
    private int line;
    private boolean inCallback;

    /** message: names this delivery's event, so that a random id differs from event to event and from try to try. */
    Interpreter(Handler handler, Effects out, String message) {
        this.handler = handler;
        this.out = out;
        this.message = message;
    }

    void handle(Map<String, Object> event) {
        try {
            call(handler.entry, List.of(new Event(event)));
        } catch (Jump j) {
            throw new BadInput(line, "break or continue stands outside of a loop.");
        } catch (ClassCastException | IndexOutOfBoundsException | NoSuchElementException | NullPointerException | IllegalArgumentException
                 | ArithmeticException | StackOverflowError e) {
            throw new BadInput(line, "this bench cannot run this line. A value has another type or is missing.");
        }
    }

    private Object call(MethodDeclaration m, List<Object> args) {
        if (++calls > 200) {
            throw new BadInput(Handler.line(m), "too many method calls. Is this a loop?");
        }
        Scope s = new Scope(null);
        for (int i = 0; i < args.size(); i++) {
            s.vars.put(m.getParameter(i).getNameAsString(), args.get(i));
        }
        try {
            run(m.getBody().orElseThrow(() -> new BadInput(Handler.line(m), "this method has no body.")), s);
        } catch (Return r) {
            return r.value;
        }
        return null;
    }

    private void run(Statement st, Scope s) {
        int line = Handler.line(st);
        this.line = line;
        if (++steps > MAX_STEPS) {
            throw new BadInput(line, "more than " + MAX_STEPS + " steps. Is this loop endless?");
        }
        switch (st) {
            case BlockStmt b -> {
                Scope in = new Scope(s);
                b.getStatements().forEach(x -> run(x, in));
            }
            case ExpressionStmt e -> eval(e.getExpression(), s);
            case IfStmt i -> {
                if (yes(i.getCondition(), s)) {
                    run(i.getThenStmt(), new Scope(s));
                } else {
                    i.getElseStmt().ifPresent(x -> run(x, new Scope(s)));
                }
            }
            case ReturnStmt r -> throw new Return(r.getExpression().map(x -> eval(x, s)).orElse(null));
            case ThrowStmt t -> {
                if (eval(t.getExpression(), s) instanceof Thrown x) {
                    throw new Thrown(x.type, x.getMessage(), line);
                }
                throw new BadInput(line, "only an exception can be thrown.");
            }
            case TryStmt t -> attempt(t, s);
            case WhileStmt w -> loop(() -> yes(w.getCondition(), s), () -> run(w.getBody(), new Scope(s)), () -> { });
            case ForStmt f -> {
                Scope in = new Scope(s);
                f.getInitialization().forEach(x -> eval(x, in));
                loop(() -> f.getCompare().map(c -> yes(c, in)).orElse(true), () -> run(f.getBody(), new Scope(in)),
                        () -> f.getUpdate().forEach(x -> eval(x, in)));
            }
            case ForEachStmt f -> {
                if (!(eval(f.getIterable(), s) instanceof List<?> l)) {
                    throw new BadInput(line, "for each needs a list.");
                }
                var it = l.iterator();
                loop(it::hasNext, () -> {
                    Scope in = new Scope(s);
                    in.vars.put(f.getVariable().getVariable(0).getNameAsString(), it.next());
                    run(f.getBody(), in);
                }, () -> { });
            }
            case BreakStmt b -> throw new Jump(true);
            case ContinueStmt c -> throw new Jump(false);
            case EmptyStmt e -> { }
            default -> throw unknown(line, st.toString());
        }
    }

    private void loop(java.util.function.BooleanSupplier go, Runnable body, Runnable next) {
        while (go.getAsBoolean()) {
            if (++steps > MAX_STEPS) {
                throw new BadInput("The loop takes more than " + MAX_STEPS + " steps.");
            }
            try {
                body.run();
            } catch (Jump j) {
                if (j.leave) {
                    return;
                }
            }
            next.run();
        }
    }

    private void attempt(TryStmt t, Scope s) {
        if (!t.getResources().isEmpty()) {
            throw unknown(Handler.line(t), "try with resources");
        }
        // A dead process runs no finally block, so only the ways out that Java has are listed here.
        RuntimeException out = null;
        try {
            guarded(t, s);
        } catch (Thrown | Return | Jump x) {
            out = x;
        }
        t.getFinallyBlock().ifPresent(f -> run(f, s));
        if (out != null) {
            throw out;
        }
    }

    private void guarded(TryStmt t, Scope s) {
        try {
            run(t.getTryBlock(), s);
        } catch (Thrown x) {
            for (CatchClause c : t.getCatchClauses()) {
                var type = c.getParameter().getType();
                List<String> names = type.isUnionType()
                        ? type.asUnionType().getElements().stream().map(e -> last(e.asString())).toList() : List.of(last(type.asString()));
                if (names.stream().anyMatch(x::is)) {
                    Scope in = new Scope(s);
                    in.vars.put(c.getParameter().getNameAsString(), x);
                    run(c.getBody(), in);
                    return;
                }
            }
            throw x;
        }
    }

    private static String last(String name) {
        return name.substring(name.lastIndexOf('.') + 1);
    }

    private boolean yes(Expression e, Scope s) {
        if (eval(e, s) instanceof Boolean b) {
            return b;
        }
        throw new BadInput(Handler.line(e), "this condition is not true or false: " + brief(e.toString()));
    }

    private Object eval(Expression e, Scope s) {
        int line = Handler.line(e);
        if (++steps > MAX_STEPS) {
            throw new BadInput(line, "more than " + MAX_STEPS + " steps. Is this loop endless?");
        }
        return switch (e) {
            case TextBlockLiteralExpr t -> t.asString();
            case StringLiteralExpr t -> t.asString();
            case BooleanLiteralExpr b -> b.getValue();
            case NullLiteralExpr n -> null;
            case IntegerLiteralExpr i -> i.asNumber().longValue();
            case LongLiteralExpr l -> l.asNumber().longValue();
            case DoubleLiteralExpr d -> d.asDouble();
            case CharLiteralExpr c -> c.getValue();
            case EnclosedExpr x -> eval(x.getInner(), s);
            case CastExpr c -> eval(c.getExpression(), s);
            case ClassExpr c -> last(c.getType().asString());
            case NameExpr n -> name(n, s);
            case ConditionalExpr c -> eval(yes(c.getCondition(), s) ? c.getThenExpr() : c.getElseExpr(), s);
            case VariableDeclarationExpr v -> {
                v.getVariables().forEach(x -> s.vars.put(x.getNameAsString(), x.getInitializer().map(i -> eval(i, s)).orElse(null)));
                yield null;
            }
            case AssignExpr a -> assign(a, s);
            case UnaryExpr u -> unary(u, s);
            case BinaryExpr b -> binary(b, s);
            case MethodCallExpr m -> method(m, s);
            case ObjectCreationExpr o -> create(o, s);
            case FieldAccessExpr f when f.getScope().toString().equals("this") -> name(new NameExpr(f.getName()), s);
            case FieldAccessExpr f -> f.getNameAsString();
            default -> throw unknown(line, e.toString());
        };
    }

    private Object name(NameExpr n, Scope s) {
        String name = n.getNameAsString();
        Scope at = s.holding(name);
        if (at != null) {
            return at.vars.get(name);
        }
        if (handler.constants.containsKey(name)) {
            return eval(handler.constants.get(name), new Scope(null));
        }
        if (handler.fields.containsKey(name)) {
            return new Field(name, handler.fields.get(name));
        }
        throw new BadInput(Handler.line(n), "“" + name + "” is not a variable or a field of this class.");
    }

    private record Field(String name, String type) { }

    private Object assign(AssignExpr a, Scope s) {
        if (!(a.getTarget() instanceof NameExpr n) || s.holding(n.getNameAsString()) == null) {
            throw new BadInput(Handler.line(a), "only local variables can be set. A listener is shared by all messages.");
        }
        Object v = eval(a.getValue(), s);
        Scope at = s.holding(n.getNameAsString());
        if (a.getOperator() != AssignExpr.Operator.ASSIGN) {
            var op = a.getOperator().toBinaryOperator().orElseThrow();
            v = compute(op, at.vars.get(n.getNameAsString()), v, Handler.line(a));
        }
        at.vars.put(n.getNameAsString(), v);
        return v;
    }

    private Object unary(UnaryExpr u, Scope s) {
        int line = Handler.line(u);
        Object v = eval(u.getExpression(), s);
        return switch (u.getOperator()) {
            case LOGICAL_COMPLEMENT -> {
                if (v instanceof Boolean b) {
                    yield !b;
                }
                throw new BadInput(line, "! needs true or false.");
            }
            case MINUS -> compute(BinaryExpr.Operator.MINUS, 0L, v, line);
            case PLUS -> v;
            case PREFIX_INCREMENT, POSTFIX_INCREMENT, PREFIX_DECREMENT, POSTFIX_DECREMENT -> {
                boolean up = u.getOperator().asString().equals("++");
                Object now = compute(up ? BinaryExpr.Operator.PLUS : BinaryExpr.Operator.MINUS, v, 1L, line);
                Scope at = u.getExpression() instanceof NameExpr n ? s.holding(n.getNameAsString()) : null;
                if (at == null) {
                    throw new BadInput(line, "only local variables can be counted up.");
                }
                at.vars.put(((NameExpr) u.getExpression()).getNameAsString(), now);
                yield u.isPrefix() ? now : v;
            }
            default -> throw unknown(line, u.toString());
        };
    }

    private Object binary(BinaryExpr b, Scope s) {
        var op = b.getOperator();
        if (op == BinaryExpr.Operator.AND) {
            return yes(b.getLeft(), s) && yes(b.getRight(), s);
        }
        if (op == BinaryExpr.Operator.OR) {
            return yes(b.getLeft(), s) || yes(b.getRight(), s);
        }
        return compute(op, eval(b.getLeft(), s), eval(b.getRight(), s), Handler.line(b));
    }

    private static Object compute(BinaryExpr.Operator op, Object a, Object b, int line) {
        if (op == BinaryExpr.Operator.EQUALS) {
            return a instanceof Number x && b instanceof Number y ? big(x).compareTo(big(y)) == 0 : Objects.equals(a, b);
        }
        if (op == BinaryExpr.Operator.NOT_EQUALS) {
            return !(boolean) compute(BinaryExpr.Operator.EQUALS, a, b, line);
        }
        if (op == BinaryExpr.Operator.PLUS && (a instanceof String || b instanceof String)) {
            String joined = text(a) + text(b);
            if (joined.length() > 10_000) {
                throw new BadInput(line, "this text grows past 10000 characters.");
            }
            return joined;
        }
        if (a == null || b == null) {
            throw new Thrown("NullPointerException", "a value is null in " + op.asString(), line);
        }
        if (!(a instanceof Number x) || !(b instanceof Number y)) {
            throw new BadInput(line, op.asString() + " needs two numbers.");
        }
        boolean whole = x instanceof Long && y instanceof Long;
        return switch (op) {
            case LESS -> big(x).compareTo(big(y)) < 0;
            case GREATER -> big(x).compareTo(big(y)) > 0;
            case LESS_EQUALS -> big(x).compareTo(big(y)) <= 0;
            case GREATER_EQUALS -> big(x).compareTo(big(y)) >= 0;
            case PLUS -> whole ? (Object) (x.longValue() + y.longValue()) : back(big(x).add(big(y)), x, y, line);
            case MINUS -> whole ? (Object) (x.longValue() - y.longValue()) : back(big(x).subtract(big(y)), x, y, line);
            case MULTIPLY -> whole ? (Object) (x.longValue() * y.longValue()) : back(big(x).multiply(big(y)), x, y, line);
            case DIVIDE, REMAINDER -> {
                if (big(y).signum() == 0) {
                    throw new Thrown("ArithmeticException", "/ by zero", line);
                }
                if (op == BinaryExpr.Operator.REMAINDER) {
                    yield whole ? (Object) (x.longValue() % y.longValue()) : back(big(x).remainder(big(y)), x, y, line);
                }
                yield whole ? (Object) (x.longValue() / y.longValue()) : back(big(x).divide(big(y), 16, RoundingMode.HALF_UP), x, y, line);
            }
            default -> throw unknown(line, op.asString());
        };
    }

    private static BigDecimal big(Number n) {
        return n instanceof BigDecimal b ? b : n instanceof Double d ? BigDecimal.valueOf(d) : BigDecimal.valueOf(n.longValue());
    }

    private static Object back(BigDecimal v, Number a, Number b, int line) {
        if (v.precision() > 100) {
            throw new BadInput(line, "a number grows past 100 digits.");
        }
        return a instanceof Double || b instanceof Double ? (Object) v.doubleValue() : v;
    }

    private Object create(ObjectCreationExpr o, Scope s) {
        String type = last(o.getType().getNameAsString());
        int line = Handler.line(o);
        List<Object> args = o.getArguments().stream().map(a -> eval(a, s)).toList();
        if (type.endsWith("Exception") || Thrown.PARENT.containsKey(type)) {
            return new Thrown(type, args.isEmpty() ? "" : text(args.getFirst()), line);
        }
        if (type.equals("BigDecimal") && args.size() == 1) {
            return new BigDecimal(text(args.getFirst()));
        }
        // A record or a small class that is sent: its values count, not its behaviour.
        Map<String, Object> fields = new LinkedHashMap<>();
        for (int i = 0; i < args.size(); i++) {
            fields.put(o.getArgument(i) instanceof NameExpr n ? n.getNameAsString()
                    : o.getArgument(i) instanceof MethodCallExpr m ? m.getNameAsString() : "value" + (i + 1), args.get(i));
        }
        fields.put("type", type);
        return new Event(fields);
    }

    private Object method(MethodCallExpr m, Scope s) {
        String name = m.getNameAsString();
        int line = Handler.line(m.getName());
        if (m.getScope().isEmpty() || m.getScope().get() instanceof ThisExpr) {
            MethodDeclaration own = handler.methods.get(name);
            if (own == null || own.getParameters().size() != m.getArguments().size()) {
                throw new BadInput(line, "there is no method " + name + "() with " + m.getArguments().size() + " parameters in this class.");
            }
            return call(own, args(m, s));
        }
        Expression target = m.getScope().get();
        if (target instanceof NameExpr n && s.holding(n.getNameAsString()) == null && !handler.fields.containsKey(n.getNameAsString())) {
            return fixed(n.getNameAsString(), m, args(m, s), line);
        }
        Object on = eval(target, s);
        if (on == null) {
            throw new Thrown("NullPointerException", brief(target.toString()) + " is null", line);
        }
        return switch (on) {
            case Field f -> field(f, m, s, line);
            case Event e -> {
                String key = e.fields().containsKey(name) ? name
                        : name.startsWith("get") && name.length() > 3 ? Character.toLowerCase(name.charAt(3)) + name.substring(4) : name;
                if (!e.fields().containsKey(key)) {
                    throw new BadInput(line, "the event has no field “" + name + "”. It has " + String.join(", ", e.fields().keySet()) + ".");
                }
                yield e.fields().get(key);
            }
            case Future f when name.equals("whenComplete") -> callback(f, m, s, line);
            case Future f -> future(f, name, line);
            case Thrown t -> name.equals("getMessage") || name.equals("toString") ? t.describe() : null;
            case Map<?, ?> map -> switch (name) {
                case "get" -> map.get(text(eval(m.getArgument(0), s)));
                case "containsKey" -> map.containsKey(text(eval(m.getArgument(0), s)));
                case "size" -> (long) map.size();
                default -> throw unknown(line, name + "() on a map");
            };
            case List<?> list -> switch (name) {
                case "isEmpty" -> list.isEmpty();
                case "size" -> (long) list.size();
                case "getFirst" -> at(list, 0, line);
                case "get" -> at(list, ((Number) eval(m.getArgument(0), s)).intValue(), line);
                case "contains" -> list.contains(eval(m.getArgument(0), s));
                default -> throw unknown(line, name + "() on a list");
            };
            default -> value(on, name, args(m, s), line);
        };
    }

    private static Object at(List<?> list, int i, int line) {
        if (i < 0 || i >= list.size()) {
            throw new Thrown("IndexOutOfBoundsException", "index " + i + " of " + list.size(), line);
        }
        return list.get(i);
    }

    private List<Object> args(MethodCallExpr m, Scope s) {
        List<Object> out = new ArrayList<>();
        m.getArguments().forEach(a -> out.add(eval(a, s)));
        return out;
    }

    /** What a callback throws stays in the future, and nobody sees it. */
    private Object callback(Future f, MethodCallExpr m, Scope s, int line) {
        if (m.getArguments().size() != 1 || !(m.getArgument(0) instanceof LambdaExpr l) || l.getParameters().size() != 2) {
            throw new BadInput(line, "whenComplete() takes a lambda with two parameters here.");
        }
        Scope in = new Scope(s);
        in.vars.put(l.getParameter(0).getNameAsString(), null);
        in.vars.put(l.getParameter(1).getNameAsString(), f.failed() == null ? null : new Thrown("KafkaProducerException", f.failed(), line));
        inCallback = true;
        try {
            run(l.getBody(), in);
        } catch (Thrown | Return x) {
            return f;
        } finally {
            inCallback = false;
        }
        return f;
    }

    private static Object future(Future f, String name, int line) {
        String text = "KafkaProducerException: " + f.failed();
        return switch (name) {
            case "get" -> {
                if (f.failed() != null) {
                    throw new Thrown("ExecutionException", text, line);
                }
                yield null;
            }
            case "join" -> {
                if (f.failed() != null) {
                    throw new Thrown("CompletionException", text, line);
                }
                yield null;
            }
            default -> throw new BadInput(line, name + "() on the result of send() is not known here. Use get(), join() or whenComplete().");
        };
    }

    /** Calls on a class name, such as String.valueOf. */
    private Object fixed(String type, MethodCallExpr m, List<Object> a, int line) {
        String call = type + "." + m.getNameAsString();
        return switch (call) {
            case "UUID.randomUUID" -> "random-" + message + "-" + ++calls;
            case "Instant.now" -> NOW;
            case "OffsetDateTime.now" -> NOW.atOffset(ZoneOffset.UTC);
            case "LocalDateTime.now" -> LocalDateTime.ofInstant(NOW, ZoneOffset.UTC);
            case "Timestamp.from" -> Timestamp.from((Instant) a.getFirst());
            case "Timestamp.valueOf" -> Timestamp.valueOf((LocalDateTime) a.getFirst());
            case "System.currentTimeMillis" -> NOW.toEpochMilli();
            case "System.nanoTime" -> 0L;
            case "String.valueOf", "Long.toString", "Integer.toString" -> text(a.getFirst());
            case "Long.valueOf", "Integer.valueOf", "Long.parseLong", "Integer.parseInt" -> {
                try {
                    yield Long.valueOf(text(a.getFirst()));
                } catch (NumberFormatException e) {
                    throw new Thrown("IllegalArgumentException", "not a number: " + brief(text(a.getFirst())), line);
                }
            }
            case "BigDecimal.valueOf" -> big((Number) a.getFirst());
            case "Objects.equals" -> Objects.equals(a.get(0), a.get(1));
            case "Math.max" -> big((Number) a.get(0)).compareTo(big((Number) a.get(1))) >= 0 ? a.get(0) : a.get(1);
            case "Math.min" -> big((Number) a.get(0)).compareTo(big((Number) a.get(1))) <= 0 ? a.get(0) : a.get(1);
            case "Map.of" -> {
                Map<String, Object> map = new java.util.TreeMap<>();
                for (int i = 0; i + 1 < a.size(); i += 2) {
                    map.put(text(a.get(i)), a.get(i + 1));
                }
                yield map;
            }
            case "List.of" -> List.copyOf(a);
            case "String.format" -> format(text(a.getFirst()), a.subList(1, a.size()), line);
            default -> {
                if (type.equalsIgnoreCase("log") || type.equalsIgnoreCase("logger") || type.equals("Thread")) {
                    yield null;
                }
                throw unknown(line, call + "()");
            }
        };
    }

    private Object value(Object on, String name, List<Object> a, int line) {
        String t = text(on);
        return switch (name) {
            case "equals" -> compute(BinaryExpr.Operator.EQUALS, on, a.getFirst(), line);
            case "toString", "name" -> t;
            case "isEmpty" -> t.isEmpty();
            case "isBlank" -> t.isBlank();
            case "length" -> (long) t.length();
            case "trim", "strip" -> t.strip();
            case "toUpperCase" -> t.toUpperCase();
            case "toLowerCase" -> t.toLowerCase();
            case "startsWith" -> t.startsWith(text(a.getFirst()));
            case "contains" -> t.contains(text(a.getFirst()));
            case "formatted" -> format(t, a, line);
            case "longValue", "intValue" -> ((Number) on).longValue();
            case "add" -> compute(BinaryExpr.Operator.PLUS, on, a.getFirst(), line);
            case "subtract" -> compute(BinaryExpr.Operator.MINUS, on, a.getFirst(), line);
            case "multiply" -> compute(BinaryExpr.Operator.MULTIPLY, on, a.getFirst(), line);
            case "compareTo" -> on instanceof Number x && a.getFirst() instanceof Number y ? (long) big(x).compareTo(big(y))
                    : (long) t.compareTo(text(a.getFirst()));
            default -> throw unknown(line, name + "()");
        };
    }

    private static String format(String f, List<Object> a, int line) {
        if (f.matches("(?s).*%[^%sdn].*")) {
            throw new BadInput(line, "only %s, %d and %n are known in a format.");
        }
        try {
            return String.format(f, a.toArray());
        } catch (java.util.IllegalFormatException e) {
            throw new Thrown("IllegalArgumentException", "the format does not fit its values", line);
        }
    }

    private Object field(Field f, MethodCallExpr m, Scope s, int line) {
        String name = m.getNameAsString();
        if (f.type().contains("Logger")) {
            return null;
        }
        if (inCallback) {
            throw new BadInput(line, "a callback runs on another thread. This bench knows only logging there.");
        }
        if (f.type().equals("KafkaTemplate")) {
            if (!name.equals("send")) {
                throw unknown(line, "KafkaTemplate." + name + "()");
            }
            List<Object> a = args(m, s);
            if (a.size() < 2 || a.size() > 3) {
                throw new BadInput(line, "send() takes a topic, a key and a value here.");
            }
            return new Future(out.send(text(a.getFirst()), a.size() == 3 ? a.get(1) : null, a.getLast(), line));
        }
        if (f.type().equals("JdbcTemplate")) {
            return jdbc(name, m, s, line);
        }
        throw new BadInput(line, "a " + f.type() + " is not known here. This bench runs JdbcTemplate and KafkaTemplate.");
    }

    @SuppressWarnings("unchecked")
    private Object jdbc(String name, MethodCallExpr m, Scope s, int line) {
        List<Object> a = args(m, s);
        if (a.isEmpty() || !(a.getFirst() instanceof String sql)) {
            throw new BadInput(line, "the first value has to be the SQL text.");
        }
        switch (name) {
            case "update" -> {
                return out.sql(sql, a.subList(1, a.size()), false, line);
            }
            case "queryForObject", "queryForList", "queryForMap" -> {
                boolean typed = m.getArguments().size() > 1 && m.getArgument(1) instanceof ClassExpr;
                List<Map<String, Object>> rows = (List<Map<String, Object>>) out.sql(sql, a.subList(typed ? 2 : 1, a.size()), true, line);
                if (name.equals("queryForList")) {
                    return typed ? rows.stream().map(r -> r.values().iterator().next()).toList() : rows;
                }
                if (rows.isEmpty()) {
                    throw new Thrown("EmptyResultDataAccessException", "expected 1 row, found 0", line);
                }
                if (rows.size() > 1) {
                    throw new Thrown("IncorrectResultSizeDataAccessException", "expected 1 row, found " + rows.size(), line);
                }
                Object one = name.equals("queryForMap") ? rows.getFirst() : rows.getFirst().values().iterator().next();
                if (typed && a.get(1).equals("Boolean") && one instanceof Long n) {
                    return n != 0;
                }
                return one;
            }
            default -> throw unknown(line, "JdbcTemplate." + name + "()");
        }
    }

    static String text(Object o) {
        return switch (o) {
            case Event e -> e.fields().toString();
            case Thrown t -> t.describe();
            case null, default -> String.valueOf(o);
        };
    }

    private static String brief(String s) {
        String t = s.replaceAll("\\s+", " ");
        return t.length() > 70 ? t.substring(0, 70) + "..." : t;
    }

    private static BadInput unknown(int line, String what) {
        return new BadInput(line, "this bench does not know “" + brief(what) + "”. It runs a part of Java, see the list under the code.");
    }
}
