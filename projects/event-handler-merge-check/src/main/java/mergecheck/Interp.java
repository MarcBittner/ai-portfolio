package mergecheck;

import com.sun.source.tree.*;
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.TreeMap;
import javax.lang.model.element.Modifier;

/** Walks through the handler statement by statement. Only the calls listed here exist, so pasted code can do nothing else. */
final class Interp {
    /** The outside world of one delivery: each call is a step at which the bench can break in. */
    interface Host {
        int update(String sql, Object[] args, long line);

        List<Map<String, Object>> query(String sql, Object[] args, long line);

        /** Returns the failure the broker reports later, or null. */
        Thrown send(String topic, String key, String payload, long line);

        void ack(long line);

        boolean inTransaction();

        void begin(long line);

        void commit(long line);

        void rollback(long line);

        void onlyRollback();

        boolean mustRollback();

        void reached(long line);
    }

    enum Lib { JDBC, KAFKA, TX, LOG, ACK }

    record Bean(Source.Type type, Map<String, Object> fields) {
    }

    record Rec(Source.Type type, Map<String, Object> parts) {
        @Override
        public String toString() {
            return json(this);
        }
    }

    record Sent(Thrown failure) {
    }

    record Row(Map<String, Object> cells) {
    }

    record Lambda(LambdaExpressionTree tree, Env env, Bean self) {
    }

    record ClassName(String name) {
    }

    private static final class Env {
        final Env up;
        final Map<String, Object> values = new HashMap<>();
        final Map<String, String> types = new HashMap<>();

        Env(Env up) {
            this.up = up;
        }

        Env holding(String name) {
            for (Env e = this; e != null; e = e.up) if (e.values.containsKey(name)) return e;
            return null;
        }
    }

    private static final class Return extends RuntimeException {
        final Object value;

        Return(Object value) {
            super(null, null, false, false);
            this.value = value;
        }
    }

    private static final class Jump extends RuntimeException {
        final boolean out;

        Jump(boolean out) {
            super(null, null, false, false);
            this.out = out;
        }
    }

    static final int MAX_STEPS = 20_000;
    private static final Object NONE = new Object();
    private static final Set<String> STATICS = Set.of("Objects", "String", "Integer", "Long", "BigDecimal", "Boolean", "Math", "List", "Map", "RoundingMode");

    private final Source src;
    private final Host host;
    private final Map<String, Bean> beans = new HashMap<>();
    private int steps;
    private int depth;

    Interp(Source src, Host host) {
        this.src = src;
        this.host = host;
    }

    void deliver(Map<String, String> event) {
        var args = new ArrayList<Object>();
        for (VariableTree p : src.listener.tree().getParameters()) args.add(p == src.acknowledgment ? Lib.ACK : record(event));
        viaProxy(bean(src.listener.owner()), src.listener, args, src.line(src.listener.tree()));
    }

    private Rec record(Map<String, String> event) {
        Source.Type type = src.types.get(Source.simple(src.event.getType()));
        var parts = new LinkedHashMap<String, Object>();
        for (VariableTree p : type.parts()) {
            String name = p.getName().toString();
            if (!event.containsKey(name)) throw new Unsupported("Events: the field " + name + " of " + type.name() + " is missing.");
            parts.put(name, convert(event.get(name), Source.simple(p.getType()), "Events: " + name));
        }
        return new Rec(type, parts);
    }

    private static Object convert(String v, String type, String where) {
        if (v == null) return null;
        try {
            return switch (type) {
                case "String" -> v;
                case "int", "Integer" -> Integer.valueOf(v);
                case "long", "Long" -> Long.valueOf(v);
                case "BigDecimal" -> new BigDecimal(v);
                case "boolean", "Boolean" -> Boolean.valueOf(v);
                default -> throw new Unsupported(where + " has the type " + type + ". The bench knows String, int, long, BigDecimal and boolean.");
            };
        } catch (NumberFormatException e) {
            throw new Unsupported(where + " is not a number.");
        }
    }

    private Bean bean(Source.Type type) {
        Bean known = beans.get(type.name());
        if (known != null) return known;
        var fields = new LinkedHashMap<String, Object>();
        Bean b = new Bean(type, fields);
        beans.put(type.name(), b);
        for (VariableTree f : type.fields()) {
            String t = Source.simple(f.getType());
            Object v = switch (t) {
                case "JdbcTemplate" -> Lib.JDBC;
                case "KafkaTemplate" -> Lib.KAFKA;
                case "TransactionTemplate" -> Lib.TX;
                case "Logger" -> Lib.LOG;
                default -> {
                    if (src.types.containsKey(t) && f.getInitializer() == null) yield bean(src.types.get(t));
                    if (f.getInitializer() != null && f.getModifiers().getFlags().contains(Modifier.FINAL)) yield coerce(t, eval(f.getInitializer(), new Env(null), b), src.line(f));
                    throw new Unsupported(src.line(f), "the bench does not know " + t + ". It works with JdbcTemplate, KafkaTemplate, TransactionTemplate and the classes you paste.");
                }
            };
            fields.put(f.getName().toString(), v);
        }
        if (type.slf4j()) fields.put("log", Lib.LOG);
        return b;
    }

    /** A call that comes from outside the bean passes Spring's proxy, and only there does @Transactional work. */
    private Object viaProxy(Bean self, Source.Method m, List<Object> args, long line) {
        if (!m.transactional()) return invoke(self, m, args, line);
        return inTransaction(line, m.rollbackForChecked(), () -> invoke(self, m, args, line));
    }

    private Object inTransaction(long line, boolean checkedToo, java.util.function.Supplier<Object> body) {
        boolean mine = !host.inTransaction();
        if (mine) host.begin(line);
        Object result;
        try {
            result = body.get();
        } catch (Thrown t) {
            // Spring commits when a checked exception leaves the method, unless told otherwise.
            boolean undo = checkedToo || t.is("RuntimeException") || !t.is("Exception");
            if (undo && !mine) host.onlyRollback();
            if (mine) {
                if (undo || host.mustRollback()) host.rollback(line);
                else host.commit(line);
            }
            throw t;
        }
        if (mine && host.mustRollback()) {
            host.rollback(line);
            throw thrown("UnexpectedRollbackException", "Transaction silently rolled back because it has been marked as rollback-only");
        }
        if (mine) host.commit(line);
        return result;
    }

    private Object invoke(Bean self, Source.Method m, List<Object> args, long line) {
        if (++depth > 30) throw new Unsupported(line, "calls go more than 30 deep.");
        try {
            var env = new Env(null);
            List<? extends VariableTree> p = m.tree().getParameters();
            for (int i = 0; i < p.size(); i++) declare(env, p.get(i), args.get(i));
            if (m.tree().getBody() == null) throw new Unsupported(line, m.name() + " has no body.");
            run(m.tree().getBody(), env, self);
            return null;
        } catch (Return r) {
            return coerce(Source.simple(m.tree().getReturnType()), r.value, line);
        } finally {
            depth--;
        }
    }

    private void declare(Env env, VariableTree v, Object value) {
        String type = Source.simple(v.getType());
        env.values.put(v.getName().toString(), coerce(type, value, src.line(v)));
        env.types.put(v.getName().toString(), type);
    }

    private Object coerce(String type, Object v, long line) {
        boolean primitive = Set.of("int", "long", "boolean").contains(type);
        if (v == null && primitive) throw thrown("NullPointerException", "null cannot become " + type);
        if (type.equals("long") && v instanceof Integer i) return i.longValue();
        if ((type.equals("int") || type.equals("Integer")) && v instanceof Long) throw new Unsupported(line, "a long does not fit into " + type + ".");
        if (type.equals("double") || type.equals("float") || type.equals("Double")) throw new Unsupported(line, "the bench counts with int, long and BigDecimal, not with " + type + ".");
        return v;
    }

    private void tick(Tree t) {
        if (++steps > MAX_STEPS) throw new Unsupported(src.line(t), "the handler runs more than 20,000 steps for one event.");
    }

    private void run(StatementTree s, Env env, Bean self) {
        tick(s);
        if (!(s instanceof BlockTree)) host.reached(src.line(s));
        switch (s) {
            case BlockTree b -> {
                var inner = new Env(env);
                for (StatementTree x : b.getStatements()) run(x, inner, self);
            }
            case VariableTree v -> {
                if (v.getInitializer() == null) {
                    env.values.put(v.getName().toString(), null);
                    env.types.put(v.getName().toString(), Source.simple(v.getType()));
                } else declare(env, v, eval(v.getInitializer(), env, self));
            }
            case ExpressionStatementTree e -> eval(e.getExpression(), env, self);
            case IfTree i -> {
                if (truth(eval(i.getCondition(), env, self), i)) run(i.getThenStatement(), new Env(env), self);
                else if (i.getElseStatement() != null) run(i.getElseStatement(), new Env(env), self);
            }
            case ReturnTree r -> throw new Return(r.getExpression() == null ? null : eval(r.getExpression(), env, self));
            case ThrowTree t -> {
                Object x = eval(t.getExpression(), env, self);
                throw x instanceof Thrown e ? e : thrown("NullPointerException", null);
            }
            case TryTree t -> attempt(t, env, self);
            case EnhancedForLoopTree f -> {
                if (!(eval(f.getExpression(), env, self) instanceof List<?> list)) throw new Unsupported(src.line(f), "a for loop needs a list.");
                for (Object x : list) {
                    var inner = new Env(env);
                    declare(inner, f.getVariable(), x);
                    try {
                        run(f.getStatement(), inner, self);
                    } catch (Jump j) {
                        if (j.out) break;
                    }
                }
            }
            case BreakTree b -> throw new Jump(true);
            case ContinueTree c -> throw new Jump(false);
            case EmptyStatementTree e -> { }
            default -> throw new Unsupported(src.line(s), "the bench does not read this kind of statement: " + first(s) + ".");
        }
    }

    private void attempt(TryTree t, Env env, Bean self) {
        if (!t.getResources().isEmpty()) throw new Unsupported(src.line(t), "the bench does not read try with resources.");
        // Not Java's own finally: a crash of the process must not run the handler's finally block.
        RuntimeException leaving = null;
        try {
            run(t.getBlock(), env, self);
        } catch (Thrown x) {
            leaving = x;
            for (CatchTree c : t.getCatches()) {
                Tree type = c.getParameter().getType();
                List<? extends Tree> wanted = type instanceof UnionTypeTree u ? u.getTypeAlternatives() : List.of(type);
                if (wanted.stream().map(Source::simple).noneMatch(w -> matches(x, w, c))) continue;
                leaving = null;
                var inner = new Env(env);
                inner.values.put(c.getParameter().getName().toString(), x);
                inner.types.put(c.getParameter().getName().toString(), "Exception");
                try {
                    run(c.getBlock(), inner, self);
                } catch (Thrown | Return | Jump y) {
                    leaving = y;
                }
                break;
            }
        } catch (Return | Jump x) {
            leaving = x;
        }
        if (t.getFinallyBlock() != null) run(t.getFinallyBlock(), env, self);
        if (leaving != null) throw leaving;
    }

    private boolean matches(Thrown x, String wanted, Tree at) {
        if (!Thrown.known(wanted) && !src.types.containsKey(wanted)) throw new Unsupported(src.line(at), "the bench does not know the exception " + wanted + ".");
        return x.is(wanted);
    }

    private boolean truth(Object v, Tree at) {
        if (v instanceof Boolean b) return b;
        if (v == null) throw thrown("NullPointerException", "null is not true or false");
        throw new Unsupported(src.line(at), "a condition must be true or false.");
    }

    Thrown thrown(String type, String message) {
        return new Thrown(type, message, src.types);
    }

    private Object eval(ExpressionTree e, Env env, Bean self) {
        tick(e);
        return switch (e) {
            case ParenthesizedTree p -> eval(p.getExpression(), env, self);
            case LiteralTree l -> {
                if (l.getValue() instanceof Double || l.getValue() instanceof Float) throw new Unsupported(src.line(l), "write decimal numbers as new BigDecimal(\"1.50\").");
                yield l.getValue() instanceof Character c ? c.toString() : l.getValue();
            }
            case IdentifierTree i -> name(i, env, self);
            case MemberSelectTree m -> member(m, env, self);
            case MethodInvocationTree c -> call(c, env, self);
            case NewClassTree n -> create(n, env, self);
            case BinaryTree b -> binary(b, env, self);
            case UnaryTree u -> unary(u, env, self);
            case AssignmentTree a -> assign(a.getVariable(), eval(a.getExpression(), env, self), env);
            case CompoundAssignmentTree a -> assign(a.getVariable(), arithmetic(switch (a.getKind()) {
                case PLUS_ASSIGNMENT -> Tree.Kind.PLUS;
                case MINUS_ASSIGNMENT -> Tree.Kind.MINUS;
                case MULTIPLY_ASSIGNMENT -> Tree.Kind.MULTIPLY;
                default -> throw new Unsupported(src.line(a), "the bench does not read " + first(a) + ".");
            }, eval(a.getVariable(), env, self), eval(a.getExpression(), env, self), a), env);
            case ConditionalExpressionTree c -> truth(eval(c.getCondition(), env, self), c) ? eval(c.getTrueExpression(), env, self) : eval(c.getFalseExpression(), env, self);
            case LambdaExpressionTree l -> new Lambda(l, env, self);
            case TypeCastTree c -> coerce(Source.simple(c.getType()), eval(c.getExpression(), env, self), src.line(c));
            default -> throw new Unsupported(src.line(e), "the bench does not read this expression: " + first(e) + ".");
        };
    }

    private static String first(Tree t) {
        String s = t.toString().strip().lines().findFirst().orElse("");
        return s.length() > 80 ? s.substring(0, 80) + "..." : s;
    }

    private Object name(IdentifierTree i, Env env, Bean self) {
        String n = i.getName().toString();
        if (n.equals("this")) return self;
        Env at = env == null ? null : env.holding(n);
        if (at != null) return at.values.get(n);
        if (self != null && self.fields.containsKey(n)) return self.fields.get(n);
        for (Source.Type t : src.types.values()) {
            for (VariableTree f : t.fields()) if (f.getName().contentEquals(n) && f.getModifiers().getFlags().contains(Modifier.STATIC) && f.getInitializer() != null) return coerce(Source.simple(f.getType()), eval(f.getInitializer(), new Env(null), null), src.line(f));
        }
        if (STATICS.contains(n) || src.types.containsKey(n)) return new ClassName(n);
        throw new Unsupported(src.line(i), "the bench does not know " + n + ".");
    }

    private Object member(MemberSelectTree m, Env env, Bean self) {
        String n = m.getIdentifier().toString();
        if (n.equals("class")) return new ClassName(Source.simple(m.getExpression()));
        Object on = eval(m.getExpression(), env, self);
        if (on instanceof Bean b && b.fields.containsKey(n)) return b.fields.get(n);
        if (on instanceof ClassName c && c.name.equals("BigDecimal")) switch (n) {
            case "ZERO": return BigDecimal.ZERO;
            case "ONE": return BigDecimal.ONE;
            case "TEN": return BigDecimal.TEN;
            default: break;
        }
        if (on instanceof ClassName c && c.name.equals("RoundingMode")) return RoundingMode.valueOf(n);
        if (on instanceof ClassName c && src.types.containsKey(c.name)) {
            Object v = bean(src.types.get(c.name)).fields.get(n);
            if (v != null) return v;
        }
        throw new Unsupported(src.line(m), "the bench does not know " + first(m) + ".");
    }

    private Object assign(ExpressionTree to, Object v, Env env) {
        Env at = to instanceof IdentifierTree i ? env.holding(i.getName().toString()) : null;
        if (at == null) throw new Unsupported(src.line(to), "the bench only assigns to local variables. A field keeps its value between events, and a restart loses it.");
        String n = to.toString();
        Object stored = coerce(at.types.getOrDefault(n, "var"), v, src.line(to));
        at.values.put(n, stored);
        return stored;
    }

    private Object unary(UnaryTree u, Env env, Bean self) {
        Object v = eval(u.getExpression(), env, self);
        return switch (u.getKind()) {
            case LOGICAL_COMPLEMENT -> !truth(v, u);
            case UNARY_MINUS -> v instanceof Integer i ? (Object) (-i) : v instanceof Long l ? (Object) (-l) : arithmetic(Tree.Kind.MINUS, 0, v, u);
            case POSTFIX_INCREMENT, PREFIX_INCREMENT, POSTFIX_DECREMENT, PREFIX_DECREMENT -> {
                boolean up = u.getKind() == Tree.Kind.POSTFIX_INCREMENT || u.getKind() == Tree.Kind.PREFIX_INCREMENT;
                boolean after = u.getKind() == Tree.Kind.POSTFIX_INCREMENT || u.getKind() == Tree.Kind.POSTFIX_DECREMENT;
                Object now = assign(u.getExpression(), arithmetic(up ? Tree.Kind.PLUS : Tree.Kind.MINUS, v, 1, u), env);
                yield after ? v : now;
            }
            default -> throw new Unsupported(src.line(u), "the bench does not read " + first(u) + ".");
        };
    }

    private Object binary(BinaryTree b, Env env, Bean self) {
        Object l = eval(b.getLeftOperand(), env, self);
        if (b.getKind() == Tree.Kind.CONDITIONAL_AND) return truth(l, b) && truth(eval(b.getRightOperand(), env, self), b);
        if (b.getKind() == Tree.Kind.CONDITIONAL_OR) return truth(l, b) || truth(eval(b.getRightOperand(), env, self), b);
        return arithmetic(b.getKind(), l, eval(b.getRightOperand(), env, self), b);
    }

    private Object arithmetic(Tree.Kind kind, Object l, Object r, Tree at) {
        if (kind == Tree.Kind.EQUAL_TO || kind == Tree.Kind.NOT_EQUAL_TO) {
            boolean same;
            if (l == null || r == null) same = l == r;
            else if (whole(l) && whole(r)) same = ((Number) l).longValue() == ((Number) r).longValue();
            else if (l instanceof Boolean && r instanceof Boolean) same = l.equals(r);
            else throw new Unsupported(src.line(at), "== compares objects by identity here. Use equals.");
            return same == (kind == Tree.Kind.EQUAL_TO);
        }
        if (kind == Tree.Kind.PLUS && (l instanceof String || r instanceof String)) return text(string(l) + string(r), at);
        if (l == null || r == null) throw thrown("NullPointerException", "null in " + first(at));
        if (!whole(l) || !whole(r)) throw new Unsupported(src.line(at), "the bench calculates here only with int and long: " + first(at) + ".");
        boolean wide = l instanceof Long || r instanceof Long;
        long a = ((Number) l).longValue(), b = ((Number) r).longValue();
        if ((kind == Tree.Kind.DIVIDE || kind == Tree.Kind.REMAINDER) && b == 0) throw thrown("ArithmeticException", "/ by zero");
        return switch (kind) {
            case PLUS -> fit(a + b, wide);
            case MINUS -> fit(a - b, wide);
            case MULTIPLY -> fit(a * b, wide);
            case DIVIDE -> fit(a / b, wide);
            case REMAINDER -> fit(a % b, wide);
            case LESS_THAN -> a < b;
            case LESS_THAN_EQUAL -> a <= b;
            case GREATER_THAN -> a > b;
            case GREATER_THAN_EQUAL -> a >= b;
            default -> throw new Unsupported(src.line(at), "the bench does not read " + first(at) + ".");
        };
    }

    private static boolean whole(Object v) {
        return v instanceof Integer || v instanceof Long;
    }

    private static Object fit(long v, boolean wide) {
        if (wide) return v;
        return (int) v;
    }

    private String text(String s, Tree at) {
        if (s.length() > 10_000) throw new Unsupported(src.line(at), "a text grows beyond 10,000 characters.");
        return s;
    }

    static String string(Object v) {
        if (v instanceof BigDecimal d) return d.toPlainString();
        return v instanceof Rec || v instanceof Map ? json(v) : String.valueOf(v);
    }

    static String json(Object v) {
        if (v instanceof Rec r) return json(r.parts);
        if (v instanceof Map<?, ?> m) {
            var out = new ArrayList<String>();
            m.forEach((k, x) -> out.add("\"" + k + "\":" + json(x)));
            return "{" + String.join(",", out) + "}";
        }
        if (v == null || v instanceof Number || v instanceof Boolean) return v instanceof BigDecimal d ? d.toPlainString() : String.valueOf(v);
        return "\"" + String.valueOf(v).replace("\\", "\\\\").replace("\"", "\\\"").replace("\n", "\\n") + "\"";
    }

    private Object create(NewClassTree n, Env env, Bean self) {
        String type = Source.simple(n.getIdentifier());
        var args = new ArrayList<Object>();
        for (ExpressionTree a : n.getArguments()) args.add(eval(a, env, self));
        Source.Type own = src.types.get(type);
        if (own != null && own.isRecord()) {
            if (args.size() != own.parts().size()) throw new Unsupported(src.line(n), type + " takes " + own.parts().size() + " values.");
            var parts = new LinkedHashMap<String, Object>();
            for (int i = 0; i < args.size(); i++) parts.put(own.parts().get(i).getName().toString(), coerce(Source.simple(own.parts().get(i).getType()), args.get(i), src.line(n)));
            return new Rec(own, parts);
        }
        if (Thrown.is(type, "Throwable", src.types)) return thrown(type, args.isEmpty() ? null : args.get(0) instanceof Thrown t ? t.toString() : string(args.get(0)));
        if (type.equals("BigDecimal") && args.size() == 1) return number(string(args.get(0)));
        throw new Unsupported(src.line(n), "the bench does not know new " + type + "(...).");
    }

    private BigDecimal number(String s) {
        if (s.length() > 40) throw thrown("NumberFormatException", null);
        try {
            BigDecimal d = new BigDecimal(s);
            if (Math.abs((long) d.scale()) > 40) throw thrown("NumberFormatException", null);
            return d;
        } catch (NumberFormatException e) {
            throw thrown("NumberFormatException", null);
        }
    }

    private Object call(MethodInvocationTree c, Env env, Bean self) {
        long line = src.line(c);
        String name;
        Object on;
        boolean inside = false;
        if (c.getMethodSelect() instanceof MemberSelectTree m) {
            name = m.getIdentifier().toString();
            on = eval(m.getExpression(), env, self);
            inside = m.getExpression().toString().equals("this");
        } else {
            name = c.getMethodSelect().toString();
            on = self;
            inside = true;
        }
        var args = new ArrayList<Object>();
        for (ExpressionTree a : c.getArguments()) args.add(eval(a, env, self));
        if (on == null) throw thrown("NullPointerException", "Cannot invoke " + name + " on null");
        Object result = switch (on) {
            case Bean b -> {
                Source.Method m = b.type.methods().stream().filter(x -> x.name().equals(name) && x.tree().getParameters().size() == args.size()).findFirst()
                    .orElseThrow(() -> new Unsupported(line, "there is no method " + name + " with " + args.size() + " values in " + b.type.name() + "."));
                yield inside ? invoke(b, m, args, line) : viaProxy(b, m, args, line);
            }
            case Lib lib -> library(lib, name, args, line);
            case Rec r when args.isEmpty() && r.parts.containsKey(name) -> r.parts.get(name);
            case Rec r when name.equals("toString") -> json(r);
            case Sent s -> sent(s, name, line);
            case Row r -> cell(r, name, args, line);
            case Thrown t when name.equals("getMessage") -> t.getMessage();
            case Thrown t when name.equals("toString") -> t.toString();
            case String s -> onString(s, name, args, c);
            case BigDecimal d -> onDecimal(d, name, args);
            case List<?> l -> onList(l, name, args);
            case Map<?, ?> m when name.equals("get") && args.size() == 1 -> m.get(args.get(0));
            case Map<?, ?> m when name.equals("containsKey") && args.size() == 1 -> m.containsKey(args.get(0));
            case ClassName k -> onClass(k.name, name, args, c);
            case Number n -> switch (name) {
                case "intValue" -> n.intValue();
                case "longValue" -> n.longValue();
                case "equals" -> n.equals(args.get(0));
                case "compareTo" -> Long.compare(n.longValue(), ((Number) args.get(0)).longValue());
                case "toString" -> n.toString();
                default -> NONE;
            };
            case Boolean b when name.equals("booleanValue") -> b;
            case Boolean b when name.equals("equals") -> b.equals(args.get(0));
            default -> NONE;
        };
        if (result == NONE) throw new Unsupported(line, "the bench does not know ." + name + "(...) here: " + first(c) + ".");
        return result;
    }

    private Object library(Lib lib, String name, List<Object> args, long line) {
        return switch (lib) {
            case LOG -> Set.of("info", "warn", "error", "debug", "trace").contains(name) ? null : NONE;
            case ACK -> {
                if (!name.equals("acknowledge")) yield NONE;
                host.ack(line);
                yield null;
            }
            case KAFKA -> {
                if (!name.equals("send") || args.size() < 2 || args.size() > 3) yield NONE;
                String key = args.size() == 3 && args.get(1) != null ? string(args.get(1)) : null;
                yield new Sent(host.send(string(args.get(0)), key, string(args.get(args.size() - 1)), line));
            }
            case TX -> {
                if (!Set.of("execute", "executeWithoutResult").contains(name) || args.size() != 1 || !(args.get(0) instanceof Lambda l)) yield NONE;
                yield inTransaction(line, false, () -> apply(l, List.of(new ClassName("TransactionStatus"))));
            }
            case JDBC -> jdbc(name, args, line);
        };
    }

    private Object apply(Lambda l, List<Object> args) {
        var env = new Env(l.env);
        for (int i = 0; i < l.tree.getParameters().size(); i++) env.values.put(l.tree.getParameters().get(i).getName().toString(), args.get(i));
        if (l.tree.getBody() instanceof ExpressionTree x) return eval(x, env, l.self);
        try {
            run((StatementTree) l.tree.getBody(), env, l.self);
            return null;
        } catch (Return r) {
            return r.value;
        }
    }

    private Object jdbc(String name, List<Object> args, long line) {
        if (args.isEmpty() || !(args.get(0) instanceof String sql)) return NONE;
        if (name.equals("update")) return host.update(sql, values(args, 1, line), line);
        if (!Set.of("queryForObject", "queryForList", "queryForMap", "query").contains(name)) return NONE;
        Object shape = args.size() > 1 && (args.get(1) instanceof ClassName || args.get(1) instanceof Lambda) ? args.get(1) : null;
        if (shape == null && (name.equals("query") || name.equals("queryForObject"))) return NONE;
        List<Map<String, Object>> rows = host.query(sql, values(args, shape == null ? 1 : 2, line), line);
        List<Object> out = new ArrayList<>();
        for (var row : rows) {
            if (shape == null) out.add(row);
            else if (shape instanceof Lambda l) out.add(apply(l, List.of(new Row(row), out.size())));
            else {
                if (row.size() != 1) throw thrown("IncorrectResultSetColumnCountException", "Incorrect column count: expected 1, actual " + row.size());
                out.add(typed(row.values().iterator().next(), ((ClassName) shape).name, line));
            }
        }
        if (name.equals("query") || name.equals("queryForList")) return out;
        if (out.isEmpty()) throw thrown("EmptyResultDataAccessException", "Incorrect result size: expected 1, actual 0");
        if (out.size() > 1) throw thrown("IncorrectResultSizeDataAccessException", "Incorrect result size: expected 1, actual " + out.size());
        return out.get(0);
    }

    private Object[] values(List<Object> args, int from, long line) {
        Object[] v = args.subList(from, args.size()).toArray();
        for (Object x : v) if (!(x == null || x instanceof String || x instanceof Number || x instanceof Boolean)) throw new Unsupported(line, "the bench cannot put this value into SQL.");
        return v;
    }

    private Object typed(Object v, String type, long line) {
        if (v == null) return null;
        if (type.equals("String")) return string(v);
        if (type.equals("Boolean") && v instanceof Boolean) return v;
        if (v instanceof Number n) switch (type) {
            case "Integer", "int": return n.intValue();
            case "Long", "long": return n.longValue();
            case "BigDecimal": return number(string(v));
            default: break;
        }
        throw new Unsupported(line, "the bench cannot read this column as " + type + ".");
    }

    private Object cell(Row r, String name, List<Object> args, long line) {
        if (args.size() != 1 || !(args.get(0) instanceof String column)) return NONE;
        if (!r.cells.containsKey(column)) throw thrown("BadSqlGrammarException", "Column " + column + " not found");
        Object v = r.cells.get(column);
        return switch (name) {
            case "getString" -> typed(v, "String", line);
            case "getInt" -> v == null ? (Object) 0 : typed(v, "Integer", line);
            case "getLong" -> v == null ? (Object) 0L : typed(v, "Long", line);
            case "getBigDecimal" -> typed(v, "BigDecimal", line);
            case "getBoolean" -> v == null ? (Object) false : typed(v, "Boolean", line);
            default -> NONE;
        };
    }

    private Object sent(Sent s, String name, long line) {
        if (name.equals("join") || name.equals("get")) {
            if (s.failure == null) return null;
            throw thrown(name.equals("get") ? "ExecutionException" : "CompletionException", s.failure.toString());
        }
        throw new Unsupported(line, "after send the bench knows join() and get().");
    }

    private Object onString(String s, String name, List<Object> a, Tree at) {
        if (a.isEmpty()) return switch (name) {
            case "isEmpty" -> s.isEmpty();
            case "isBlank" -> s.isBlank();
            case "length" -> s.length();
            case "trim", "strip" -> s.strip();
            case "toLowerCase" -> s.toLowerCase(java.util.Locale.ROOT);
            case "toUpperCase" -> s.toUpperCase(java.util.Locale.ROOT);
            case "toString" -> s;
            default -> NONE;
        };
        if (name.equals("equals")) return s.equals(a.get(0));
        if (name.equals("formatted")) return format(s, a, at);
        if (a.size() == 1 && a.get(0) instanceof String o) return switch (name) {
            case "equalsIgnoreCase" -> s.equalsIgnoreCase(o);
            case "startsWith" -> s.startsWith(o);
            case "endsWith" -> s.endsWith(o);
            case "contains" -> s.contains(o);
            case "compareTo" -> s.compareTo(o);
            case "concat" -> text(s + o, at);
            default -> NONE;
        };
        return NONE;
    }

    /** Only %s, %d and %%, so a width cannot blow up the memory. */
    private String format(String f, List<Object> args, Tree at) {
        var out = new StringBuilder();
        int n = 0;
        for (int i = 0; i < f.length(); i++) {
            if (f.charAt(i) != '%') out.append(f.charAt(i));
            else if (++i < f.length() && f.charAt(i) == '%') out.append('%');
            else if (i < f.length() && (f.charAt(i) == 's' || f.charAt(i) == 'd') && n < args.size()) out.append(string(args.get(n++)));
            else throw new Unsupported(src.line(at), "the bench knows only %s and %d in a format, with one value for each.");
            text(out.toString(), at);
        }
        return out.toString();
    }

    private Object onDecimal(BigDecimal d, String name, List<Object> a) {
        if (a.isEmpty()) return switch (name) {
            case "signum" -> d.signum();
            case "negate" -> d.negate();
            case "abs" -> d.abs();
            case "intValue" -> d.intValue();
            case "longValue" -> d.longValue();
            case "toString", "toPlainString" -> d.toPlainString();
            default -> NONE;
        };
        if (name.equals("equals")) return d.equals(a.get(0));
        if (name.equals("setScale") && a.get(0) instanceof Integer n && n >= 0 && n <= 10) return d.setScale(n, a.size() > 1 && a.get(1) instanceof RoundingMode r ? r : RoundingMode.HALF_UP);
        if (a.get(0) == null) throw thrown("NullPointerException", null);
        if (!(a.get(0) instanceof BigDecimal o)) return NONE;
        return switch (name) {
            case "add" -> d.add(o);
            case "subtract" -> d.subtract(o);
            case "multiply" -> number(d.multiply(o).toPlainString());
            case "compareTo" -> d.compareTo(o);
            case "min" -> d.min(o);
            case "max" -> d.max(o);
            default -> NONE;
        };
    }

    private Object onList(List<?> l, String name, List<Object> a) {
        return switch (name) {
            case "isEmpty" -> l.isEmpty();
            case "size" -> l.size();
            case "contains" -> l.contains(a.get(0));
            case "getFirst" -> {
                if (l.isEmpty()) throw thrown("NoSuchElementException", null);
                yield l.get(0);
            }
            case "get" -> {
                int i = (Integer) a.get(0);
                if (i < 0 || i >= l.size()) throw thrown("IndexOutOfBoundsException", "Index " + i + " out of bounds for length " + l.size());
                yield l.get(i);
            }
            default -> NONE;
        };
    }

    private Object onClass(String type, String name, List<Object> a, Tree at) {
        switch (type + "." + name) {
            case "Objects.equals": return Objects.equals(a.get(0), a.get(1));
            case "Objects.isNull": return a.get(0) == null;
            case "Objects.nonNull": return a.get(0) != null;
            case "Objects.requireNonNull":
                if (a.get(0) == null) throw thrown("NullPointerException", null);
                return a.get(0);
            case "String.valueOf": return string(a.get(0));
            case "String.format": return format((String) a.get(0), a.subList(1, a.size()), at);
            case "Integer.parseInt", "Integer.valueOf", "Long.parseLong", "Long.valueOf":
                try {
                    return type.equals("Integer") ? (Object) Integer.valueOf(string(a.get(0))) : (Object) Long.valueOf(string(a.get(0)));
                } catch (NumberFormatException e) {
                    throw thrown("NumberFormatException", "For input string: \"" + a.get(0) + "\"");
                }
            case "BigDecimal.valueOf": return number(string(a.get(0)));
            case "Math.max", "Math.min":
                if (whole(a.get(0)) && whole(a.get(1))) {
                    long x = ((Number) a.get(0)).longValue(), y = ((Number) a.get(1)).longValue();
                    return fit(name.equals("max") ? Math.max(x, y) : Math.min(x, y), a.get(0) instanceof Long || a.get(1) instanceof Long);
                }
                return NONE;
            case "Math.abs": return whole(a.get(0)) ? fit(Math.abs(((Number) a.get(0)).longValue()), a.get(0) instanceof Long) : NONE;
            case "List.of": return new ArrayList<>(a);
            case "Map.of": {
                var m = new TreeMap<String, Object>();
                for (int i = 0; i + 1 < a.size(); i += 2) m.put(string(a.get(i)), a.get(i + 1));
                return m;
            }
            case "Boolean.TRUE", "Boolean.FALSE": return NONE;
            default:
                Source.Type own = src.types.get(type);
                if (own == null) return NONE;
                Source.Method m = own.methods().stream().filter(x -> x.name().equals(name) && x.tree().getModifiers().getFlags().contains(Modifier.STATIC) && x.tree().getParameters().size() == a.size()).findFirst().orElse(null);
                return m == null ? NONE : invoke(null, m, Arrays.asList(a.toArray()), src.line(at));
        }
    }
}
