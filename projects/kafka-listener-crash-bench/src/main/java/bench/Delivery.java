package bench;

import com.fasterxml.jackson.annotation.JsonIgnore;
import java.sql.Connection;
import java.sql.SQLException;
import java.sql.Savepoint;
import java.util.ArrayList;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Future;

/** Plays one story: messages arrive, something breaks, the broker delivers again. Every wait and every order is given, so it can be repeated. */
class Delivery {
    enum Trouble { NONE, CRASH, DATABASE, BROKER }

    /** at: after which outside step the consumer dies, or which statement or send fails. Only the first try is hit. */
    record Fault(Trouble trouble, int at) {
        static final Fault NONE = new Fault(Trouble.NONE, 0);
    }

    /** second: the message another consumer handles at the same time, or -1. */
    record Phase(int first, int second, Fault fault, boolean[] path) {
        static Phase of(int event) {
            return new Phase(event, -1, Fault.NONE, new boolean[0]);
        }
    }

    record Step(int consumer, int line, String kind, String text) { }

    record Outcome(Map<String, List<String>> tables, List<String> sent, List<Step> steps, List<Boolean> taken, @JsonIgnore int[] effects,
                   @JsonIgnore int[] statements, @JsonIgnore int[] sends, boolean parked, boolean committedChecked, boolean ignoredSend) { }

    private static final class Crash extends RuntimeException {
        Crash() {
            super(null, null, false, false);
        }
    }

    private static final String COMMIT_FAILED = "TransactionSystemException";
    static final int TRIES = 3;
    private final Handler handler;
    private final Db db;
    private final List<Map<String, Object>> events;
    private final List<String> names;
    private final ExecutorService pool;

    private final List<Step> steps = Collections.synchronizedList(new ArrayList<>());
    private final List<String> sent = Collections.synchronizedList(new ArrayList<>());
    private final int[] effects;
    private final int[] statements;
    private final int[] sends;
    private final int[] deliveries;
    private boolean parked;
    private boolean committedChecked;
    private volatile boolean ignoredSend;

    Delivery(Handler handler, Db db, List<Map<String, Object>> events, List<String> names, ExecutorService pool) {
        this.handler = handler;
        this.db = db;
        this.events = events;
        this.names = names;
        this.pool = pool;
        effects = new int[events.size()];
        statements = new int[events.size()];
        sends = new int[events.size()];
        deliveries = new int[events.size()];
    }

    Outcome play(List<Phase> phases) {
        try {
            db.reset();
            List<Boolean> taken = List.of();
            for (Phase p : phases) {
                if (p.second() < 0) {
                    new Consumer(0, null).take(p.first(), p.fault());
                } else {
                    taken = together(p);
                }
            }
            return new Outcome(db.snapshot(), List.copyOf(sent), List.copyOf(steps), taken, effects, statements, sends, parked,
                    committedChecked, ignoredSend);
        } catch (SQLException e) {
            throw new BadInput("Tables: " + Db.first(e.getMessage()));
        }
    }

    private List<Boolean> together(Phase p) {
        Baton baton = new Baton(p.path());
        List<Future<?>> both = new ArrayList<>();
        for (int c = 0; c < 2; c++) {
            int me = c;
            both.add(pool.submit(() -> {
                try {
                    baton.start(me);
                    new Consumer(me, baton).take(me == 0 ? p.first() : p.second(), Fault.NONE);
                    baton.finish(me);
                } catch (RuntimeException e) {
                    baton.breakOff();
                    throw e;
                }
            }));
        }
        RuntimeException wrong = null;
        for (Future<?> f : both) {
            try {
                f.get();
            } catch (ExecutionException e) {
                // The consumer that broke off first carries the real reason, the other one only a lost baton.
                if (wrong == null || wrong.getMessage().startsWith("The two consumers")) {
                    wrong = e.getCause() instanceof RuntimeException r ? r : new IllegalStateException(e.getCause());
                }
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                throw new IllegalStateException(e);
            }
        }
        if (wrong != null) {
            throw wrong;
        }
        return baton.taken;
    }

    private final class Consumer implements Effects {
        private final int me;
        private final Baton baton;
        private final Connection c;
        private Fault fault = Fault.NONE;
        private int event;
        private int effect;
        private int statement;
        private int send;
        private boolean dead;
        /** PostgreSQL ends a transaction at the first failed statement: later statements fail, and a commit rolls back without an error. */
        private boolean spoiled;

        Consumer(int me, Baton baton) {
            this.me = me;
            this.baton = baton;
            this.c = db.consumer[me];
        }

        void take(int event, Fault first) throws BadInput {
            this.event = event;
            for (int attempt = 1; attempt <= TRIES; attempt++) {
                fault = attempt == 1 ? first : Fault.NONE;
                effect = 0;
                statement = 0;
                send = 0;
                dead = false;
                spoiled = false;
                int n;
                synchronized (deliveries) {
                    n = ++deliveries[event];
                }
                step(0, "deliver", names.get(event) + " arrives" + (n > 1 ? " again" : ""));
                try {
                    if (once(n)) {
                        effects[event] = Math.max(effects[event], effect);
                        statements[event] = Math.max(statements[event], statement);
                        sends[event] = Math.max(sends[event], send);
                        step(0, "ack", "Kafka is told that " + names.get(event) + " was handled");
                        return;
                    }
                } catch (SQLException e) {
                    throw new BadInput("The database says: " + Db.first(e.getMessage()));
                }
            }
            parked = true;
            step(0, "parked", "After " + TRIES + " tries " + names.get(event) + " goes to the dead letter topic");
        }

        private boolean once(int n) throws SQLException {
            boolean tx = handler.transactional;
            c.setAutoCommit(!tx);
            try {
                new Interpreter(handler, this, (event + 1) + "-" + n).handle(events.get(event));
                if (tx) {
                    gate();
                    end(true, "The database keeps all of it");
                    count();
                }
                return true;
            } catch (Thrown t) {
                step(t.line, "error", t.describe());
                if (tx && !t.type.equals(COMMIT_FAILED)) {
                    boolean back = t.unchecked() || handler.rollbackForChecked;
                    if (back || dead) {
                        end(false, "The database takes all of it back");
                    } else {
                        end(true, "The database keeps all of it. " + t.type + " is a checked exception, and @Transactional commits on those");
                        committedChecked = true;
                    }
                }
                return false;
            } catch (Crash x) {
                if (!c.getAutoCommit()) {
                    c.rollback();
                }
                step(0, "crash", "The consumer dies here" + (tx ? ". What was not committed is gone" : ""));
                if (baton != null) {
                    baton.unlocked(me);
                }
                return false;
            }
        }

        private void end(boolean commit, String text) throws SQLException {
            try {
                if (commit && dead) {
                    throw new Thrown(COMMIT_FAILED, "the connection is gone, nothing was committed", 0);
                }
                if (commit && spoiled) {
                    c.rollback();
                    step(0, "rollback", "Commit is called, but a statement in this transaction failed. The database rolls back and nobody is told");
                    return;
                }
                if (commit) {
                    c.commit();
                } else {
                    c.rollback();
                }
                step(0, commit ? "commit" : "rollback", text);
            } catch (SQLException e) {
                c.rollback();
                throw new Thrown(COMMIT_FAILED, Db.first(e.getMessage()), 0);
            } finally {
                if (baton != null) {
                    baton.unlocked(me);
                }
            }
        }

        private void gate() {
            if (baton != null) {
                baton.gate(me);
            }
        }

        private void count() {
            effect++;
            if (fault.trouble() == Trouble.CRASH && fault.at() == effect) {
                throw new Crash();
            }
        }

        private void step(int line, String kind, String text) {
            if (steps.size() < 400) {
                steps.add(new Step(me + 1, line, kind, text));
            }
        }

        @Override
        public Object sql(String sql, List<Object> args, boolean query, int line) {
            gate();
            if (dead) {
                throw new Thrown("DataAccessResourceFailureException", "this connection is closed", line);
            }
            if (spoiled) {
                throw new Thrown("UncategorizedSQLException", "current transaction is aborted, commands ignored until end of transaction block", line);
            }
            if (fault.trouble() == Trouble.DATABASE && fault.at() == ++statement) {
                try {
                    if (!c.getAutoCommit()) {
                        c.rollback();
                        dead = true;
                    }
                } catch (SQLException e) {
                    throw new IllegalStateException(e);
                }
                step(line, "database", "The database connection drops before this statement runs");
                throw new Thrown("DataAccessResourceFailureException", "the connection to the database was lost", line);
            } else if (fault.trouble() != Trouble.DATABASE) {
                statement++;
            }
            boolean waited = false;
            while (true) {
                Savepoint before = null;
                try {
                    before = baton == null || c.getAutoCommit() ? null : c.setSavepoint();
                    Object result = Db.run(c, sql, args, query, line);
                    step(line, query ? "read" : "write", filled(sql, args) + (query ? "  gives " + rows(result) : "  changes " + result + (result.equals(1L) ? " row" : " rows")));
                    if (c.getAutoCommit() && baton != null) {
                        baton.unlocked(me);
                    }
                    count();
                    return result;
                } catch (SQLException e) {
                    boolean lock = "55P03".equals(e.getSQLState());
                    if (lock && baton != null) {
                        if (!waited) {
                            step(line, "wait", "Waits for a row the other consumer has locked");
                            waited = true;
                        }
                        try {
                            if (before != null) {
                                c.rollback(before);
                            }
                        } catch (SQLException x) {
                            throw new IllegalStateException(x);
                        }
                        if (baton.locked(me)) {
                            continue;
                        }
                    }
                    spoiled = !autoCommit();
                    throw failure(e, lock, line);
                }
            }
        }

        private boolean autoCommit() {
            try {
                return c.getAutoCommit();
            } catch (SQLException e) {
                throw new IllegalStateException(e);
            }
        }

        private Thrown failure(SQLException e, boolean lock, int line) {
            String state = String.valueOf(e.getSQLState());
            String text = Db.first(e.getMessage());
            if (state.equals("57014")) {
                throw new BadInput(line, "this statement runs longer than a second.");
            }
            if (state.startsWith("42") || state.startsWith("07") || state.startsWith("0A")) {
                throw new BadInput(line, "the database says: " + text);
            }
            return new Thrown(lock ? "CannotAcquireLockException" : state.equals("23505") ? "DuplicateKeyException"
                    : state.startsWith("25") ? "UncategorizedSQLException" : "DataIntegrityViolationException",
                    lock ? "both consumers wait for each other" : text, line);
        }

        @Override
        public String send(String topic, Object key, Object value, int line) {
            gate();
            String text = topic + (key == null ? "" : ", key " + Interpreter.text(key)) + ": " + Interpreter.text(value);
            if (text.length() > 2000) {
                throw new BadInput(line, "this message is longer than 2000 characters.");
            }
            if (fault.trouble() == Trouble.BROKER && fault.at() == ++send) {
                step(line, "broker", "The broker does not take “" + text + "”. send() still returns, with a future that has failed");
                ignoredSend = true;
                return "the broker did not answer in time";
            } else if (fault.trouble() != Trouble.BROKER) {
                send++;
            }
            sent.add(text);
            step(line, "send", text);
            count();
            return null;
        }
    }

    static String filled(String sql, List<Object> args) {
        StringBuilder b = new StringBuilder();
        int n = 0;
        for (char ch : sql.replaceAll("\\s+", " ").strip().toCharArray()) {
            if (ch == '?' && n < args.size()) {
                Object a = args.get(n++);
                b.append(a instanceof Number ? a.toString() : a == null ? "NULL" : "'" + a + "'");
            } else {
                b.append(ch);
            }
        }
        return b.length() > 300 ? b.substring(0, 300) + "..." : b.toString();
    }

    private static String rows(Object result) {
        List<?> rows = (List<?>) result;
        if (rows.isEmpty()) {
            return "nothing";
        }
        if (rows.size() == 1 && rows.getFirst() instanceof Map<?, ?> m) {
            return new LinkedHashMap<>(m).values().stream().map(String::valueOf).reduce((a, b) -> a + ", " + b).orElse("");
        }
        return rows.size() + " rows";
    }
}
