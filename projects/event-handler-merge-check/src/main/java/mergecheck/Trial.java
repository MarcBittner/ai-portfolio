package mergecheck;

import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.ResultSetMetaData;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.TreeSet;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;
import java.util.function.Function;
import java.util.function.Supplier;

/** One run of the sample events against a new database, with the trouble that the plan asks for. */
final class Trial implements AutoCloseable {
    enum Kind { DB, SEND, ACK, COMMIT }

    enum Trouble { NONE, DIE, FAIL, FAIL_ALONE }

    record Step(String consumer, String event, int attempt, long line, String what, String result, String mark, World.State after) {
    }

    static final int TRIES = 3;
    static final int MAX_POINTS = 40;
    private static final ExecutorService THREADS = Executors.newCachedThreadPool(r -> {
        var t = new Thread(null, r, "consumer", 512 * 1024);
        t.setDaemon(true);
        return t;
    });

    final Source src;
    final World world;
    final List<Step> steps = new ArrayList<>();
    final Set<Long> lines;
    final boolean detailed;
    boolean neverAcknowledged;
    boolean givenUp;
    private World.State shown;
    private final List<Delivery> deliveries = new ArrayList<>();

    Trial(Source src, List<String> schema, Set<Long> lines, boolean detailed) {
        this.src = src;
        this.lines = lines;
        this.detailed = detailed;
        this.world = new World(schema);
    }

    /** The process dies here. Nothing in the handler can catch it. */
    private static final class Death extends RuntimeException {
        Death() {
            super(null, null, false, false);
        }
    }

    /** One delivery of one event to one consumer. It stops before each step until the plan lets it go on. */
    final class Delivery implements Interp.Host {
        final String consumer;
        final Map<String, String> event;
        final int attempt;
        private final Semaphore go = new Semaphore(0);
        private final Semaphore back = new Semaphore(0);
        final List<Kind> passed = new ArrayList<>();
        Trouble trouble = Trouble.NONE;
        boolean waiting;
        private volatile boolean waited;
        volatile boolean over;
        boolean died;
        boolean acknowledged;
        RuntimeException problem;
        Thrown left;
        private Connection connection;
        private volatile boolean open;
        private boolean spoiled;
        private boolean aborted;
        private volatile Thread thread;

        Delivery(String consumer, Map<String, String> event, int attempt) {
            this.consumer = consumer;
            this.event = event;
            this.attempt = attempt;
            deliveries.add(this);
            THREADS.execute(this::work);
            until(null);
        }

        private void work() {
            thread = Thread.currentThread();
            try {
                connection = world.connect();
                connection.setAutoCommit(true);
                new Interp(src, this).deliver(event);
            } catch (Death d) {
                died = true;
            } catch (Thrown t) {
                left = t;
            } catch (StackOverflowError e) {
                problem = new Unsupported("The handler goes too deep for the bench.");
            } catch (SQLException e) {
                problem = new Unsupported("The database refused the connection.");
            } catch (RuntimeException e) {
                problem = e;
            } finally {
                try {
                    if (connection != null) {
                        if (open) connection.rollback();
                        connection.close();
                    }
                } catch (SQLException e) {
                    // The run is over either way, and the database is thrown away after it.
                }
                over = true;
                back.release();
            }
        }

        /** Waits until this delivery stops at its next step, or hangs on a row that the other one holds. */
        private void until(Delivery other) {
            try {
                int seen = 0;
                for (int ms = 0; !back.tryAcquire(1, TimeUnit.MILLISECONDS); ms++) {
                    if (other != null && other.open && (seen += inLock()) >= 3) {
                        waited = true;
                        waiting = true;
                        return;
                    }
                    if (ms > 5000) throw new Unsupported("A step takes longer than 5 seconds.");
                }
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                throw new Unsupported("The bench was stopped.");
            }
            if (problem != null) throw problem;
        }

        /** For a row H2 sleeps, which one look proves. For a unique key it tries again and again, so that takes three looks. */
        private int inLock() {
            for (StackTraceElement e : thread.getStackTrace()) {
                if (e.getMethodName().equals("waitForThisToEnd")) return 3;
                if (e.getMethodName().equals("checkUnique")) return 1;
            }
            return 0;
        }

        /** Does the waiting step and stops before the next one. */
        void advance(Trouble with, Delivery other) {
            trouble = with;
            go.release();
            until(other);
        }

        /** The other one has moved. Without its transaction the lock is gone, and the step can end. */
        void retry(Delivery other) {
            if (!waiting) return;
            waiting = false;
            until(other);
            if (!granted) return;
            granted = false;
            go.release();
            until(other);
        }

        private void stop() {
            back.release();
            go.acquireUninterruptibly();
        }

        private volatile boolean granted;

        /** After a lock was waited for, the other delivery may still be writing its own step down. */
        private boolean turn() {
            if (!waited) return false;
            waited = false;
            granted = true;
            stop();
            return true;
        }

        /** Waits for the plan, then does the step. */
        private <T> T step(Kind kind, long line, String what, Supplier<T> action, Function<T, String> result) {
            if (passed.size() >= MAX_POINTS) throw new Unsupported(line, "the handler makes more than 40 calls for one event.");
            waited = false;
            stop();
            Trouble now = trouble;
            trouble = Trouble.NONE;
            if (now == Trouble.DIE) {
                note(line, "The process dies before: " + what, open ? "open transaction rolled back" : "", "die");
                throw new Death();
            }
            passed.add(kind);
            if (aborted && kind == Kind.DB) {
                note(line, what, "refused, the transaction has already failed", "fail");
                throw thrown("UncategorizedSQLException", "current transaction is aborted, commands ignored until end of transaction block");
            }
            if ((now == Trouble.FAIL || now == Trouble.FAIL_ALONE) && kind == Kind.DB) {
                if (now == Trouble.FAIL) abort();
                note(line, what, "the database times out" + (open ? now == Trouble.FAIL ? ", the transaction has failed" : ", the transaction goes on" : ""), "fail");
                throw thrown("QueryTimeoutException", "Statement timed out");
            }
            if (kind == Kind.COMMIT && (aborted || now == Trouble.FAIL)) {
                quiet(Connection::rollback);
                end();
                note(line, what, "the commit fails, rolled back", "fail");
                throw thrown("TransactionSystemException", "Could not commit JDBC transaction");
            }
            fail = now == Trouble.FAIL;
            try {
                T value = action.get();
                boolean waited = turn();
                note(line, what, result.apply(value) + (waited ? " (after waiting for the lock)" : ""), fail ? "fail" : kind == Kind.COMMIT ? "commit" : waited ? "wait" : "");
                return value;
            } catch (Thrown t) {
                boolean waited = turn();
                abort();
                note(line, what, (t.type.equals("CannotAcquireLockException") ? "deadlock, this one loses" : t.type) + (waited ? " (after waiting for the lock)" : ""), "fail");
                throw t;
            }
        }

        /** As in PostgreSQL, a failed statement ends its transaction: nothing after it counts. */
        private void abort() {
            if (!open) return;
            quiet(Connection::rollback);
            aborted = true;
        }

        private boolean fail;

        private Thrown thrown(String type, String message) {
            return new Thrown(type, message, src.types);
        }

        private void note(long line, String what, String result, String mark) {
            record(new Step(consumer, Events.key(event), attempt, line, what, result, mark, null));
        }

        private interface Work {
            void on(Connection c) throws SQLException;
        }

        private void quiet(Work w) {
            try {
                w.on(connection);
            } catch (SQLException e) {
                throw new Unsupported("The database failed: " + World.words(e) + ".");
            }
        }

        private RuntimeException failure(SQLException e, long line) {
            int code = e.getErrorCode();
            if (code == 40001 || code == 50200 || code == 90131) return thrown("CannotAcquireLockException", "Deadlock detected");
            if (code == 23505) return thrown("DuplicateKeyException", World.words(e));
            if (code / 1000 == 23) return thrown("DataIntegrityViolationException", World.words(e));
            if (code / 1000 == 22) return thrown("DataIntegrityViolationException", World.words(e));
            return new Unsupported(line, "the database says: " + World.words(e) + ".");
        }

        @Override
        public int update(String sql, Object[] args, long line) {
            Sql.statement(sql, false, line);
            return step(Kind.DB, line, filled(sql, args), () -> {
                try (PreparedStatement s = prepare(sql, args, line)) {
                    int rows = s.executeUpdate();
                    if (rows > World.MAX_ROWS) throw new Unsupported(line, "one statement writes more than 200 rows.");
                    return rows;
                } catch (SQLException e) {
                    throw failure(e, line);
                }
            }, n -> n == 1 ? "1 row" : n + " rows");
        }

        @Override
        public List<Map<String, Object>> query(String sql, Object[] args, long line) {
            Sql.statement(sql, true, line);
            return step(Kind.DB, line, filled(sql, args), () -> {
                try (PreparedStatement s = prepare(sql, args, line); ResultSet r = s.executeQuery()) {
                    ResultSetMetaData m = r.getMetaData();
                    var rows = new ArrayList<Map<String, Object>>();
                    while (r.next()) {
                        if (rows.size() >= World.MAX_ROWS) throw new Unsupported(line, "the query returns more than 200 rows.");
                        // In the order of the columns, and found by name in any case, as Spring does it.
                        var row = new java.util.LinkedHashMap<String, Object>();
                        for (int i = 1; i <= m.getColumnCount(); i++) row.put(m.getColumnLabel(i).toLowerCase(Locale.ROOT), r.getObject(i));
                        rows.add(row);
                    }
                    return (List<Map<String, Object>>) (List<?>) rows;
                } catch (SQLException e) {
                    throw failure(e, line);
                }
            }, rows -> rows.isEmpty() ? "no row" : rows.size() == 1 ? values(rows.get(0)) : rows.size() + " rows");
        }

        private PreparedStatement prepare(String sql, Object[] args, long line) throws SQLException {
            PreparedStatement s = connection.prepareStatement(sql);
            int wanted = s.getParameterMetaData().getParameterCount();
            if (wanted != args.length) {
                s.close();
                throw new Unsupported(line, "the SQL has " + wanted + " question marks and gets " + args.length + " values.");
            }
            for (int i = 0; i < args.length; i++) s.setObject(i + 1, args[i]);
            return s;
        }

        @Override
        public Thrown send(String topic, String key, String payload, long line) {
            var message = new World.Message(topic, key, payload);
            return step(Kind.SEND, line, "send " + message, () -> {
                if (fail) return thrown("KafkaException", "Topic " + topic + " not present in metadata after 60000 ms.");
                world.sent.add(message);
                return null;
            }, failure -> failure == null ? "sent" : "the broker refuses it");
        }

        @Override
        public void ack(long line) {
            step(Kind.ACK, line, "acknowledge the event", () -> {
                acknowledged = true;
                return "";
            }, x -> "the broker will not deliver it again");
        }

        @Override
        public boolean inTransaction() {
            return open;
        }

        @Override
        public void begin(long line) {
            quiet(c -> c.setAutoCommit(false));
            open = true;
            spoiled = false;
            aborted = false;
        }

        @Override
        public void commit(long line) {
            step(Kind.COMMIT, line, "commit", () -> {
                quiet(Connection::commit);
                return "";
            }, x -> "saved");
            end();
        }

        @Override
        public void rollback(long line) {
            quiet(Connection::rollback);
            end();
            note(line, "roll back", "nothing of this transaction is kept", "undo");
        }

        private void end() {
            open = false;
            quiet(c -> c.setAutoCommit(true));
        }

        @Override
        public void onlyRollback() {
            spoiled = true;
        }

        @Override
        public boolean mustRollback() {
            return spoiled;
        }

        @Override
        public void reached(long line) {
            lines.add(line);
        }
    }

    private void record(Step s) {
        World.State now = null;
        if (detailed) {
            now = world.state();
            if (now.equals(shown)) now = null;
            else shown = now;
        }
        steps.add(new Step(s.consumer, s.event, s.attempt, s.line, s.what, s.result, s.mark, now));
    }

    private static String values(Map<String, Object> row) {
        if (row.size() == 1) return Interp.string(row.values().iterator().next());
        var out = new ArrayList<String>();
        row.forEach((k, v) -> out.add(k + " " + Interp.string(v)));
        return String.join(", ", out);
    }

    private static String filled(String sql, Object[] args) {
        var out = new StringBuilder();
        int n = 0;
        for (char c : sql.replaceAll("\\s+", " ").strip().toCharArray()) {
            if (c == '?' && n < args.length) {
                Object a = args[n++];
                out.append(a instanceof String s ? "'" + s + "'" : Interp.string(a));
            } else out.append(c);
        }
        return out.toString();
    }

    /** Runs one delivery to its end, with the trouble before or at the step of that number. Returns the steps it had. */
    int serve(String consumer, Map<String, String> event, int attempt, int at, Trouble trouble) {
        var d = new Delivery(consumer, event, attempt);
        for (int i = 0; !d.over; i++) {
            d.advance(i == at ? trouble : Trouble.NONE, null);
        }
        int n = d.passed.size();
        settle(d);
        return n;
    }

    /** What the listener container does after a delivery: go on, or deliver again. */
    void settle(Delivery d) {
        if (d.died) {
            if (d.acknowledged) record(new Step(d.consumer, Events.key(d.event), d.attempt, 0, "The event was already acknowledged", "it does not come back", "lost", null));
            else serve(d.consumer, d.event, d.attempt + 1, -1, Trouble.NONE);
        } else if (d.left != null) {
            if (d.attempt < TRIES) {
                record(new Step(d.consumer, Events.key(d.event), d.attempt, 0, "The handler leaves with " + d.left.type, "delivered again", "again", null));
                serve(d.consumer, d.event, d.attempt + 1, -1, Trouble.NONE);
            } else {
                givenUp = true;
                record(new Step(d.consumer, Events.key(d.event), d.attempt, 0, "The handler leaves with " + d.left, "given up after " + TRIES + " tries", "lost", null));
            }
        } else if (src.acknowledgment != null && !d.acknowledged) {
            neverAcknowledged = true;
        }
    }

    /** Consumer A does i steps, then B does j, then A ends, then B ends. Returns false when a plan runs past the steps there are. */
    boolean together(Map<String, String> a, Map<String, String> b, int i, int j) {
        var one = new Delivery("A", a, 1);
        run(one, null, i);
        if (one.over) {
            finish(one);
            return false;
        }
        var two = new Delivery("B", b, 1);
        run(two, one, j);
        boolean real = !two.over || !one.over;
        run(one, two, Integer.MAX_VALUE);
        run(two, one, Integer.MAX_VALUE);
        settle(one);
        settle(two);
        return real;
    }

    private void finish(Delivery d) {
        run(d, null, Integer.MAX_VALUE);
        settle(d);
    }

    private void run(Delivery d, Delivery other, int steps) {
        for (int i = 0; i < steps && !d.over; i++) {
            d.advance(Trouble.NONE, other);
            if (other != null) other.retry(d);
            for (int n = 0; d.waiting; n++) {
                if (other.over || n > 2 * MAX_POINTS + 5000) throw new Unsupported("A step waits for a lock that nobody gives back.");
                if (!other.waiting) other.advance(Trouble.NONE, d);
                // When each holds what the other wants, the database picks a loser.
                other.retry(d);
                d.retry(other);
            }
        }
    }

    @Override
    public void close() {
        // A trial that was broken off can leave a delivery waiting for its next step.
        for (Delivery d : deliveries) while (!d.over) {
            d.trouble = Trouble.DIE;
            d.go.release();
            try {
                d.back.tryAcquire(20, TimeUnit.MILLISECONDS);
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                return;
            }
        }
        world.close();
    }

    static Set<Long> lineSet() {
        return new TreeSet<>();
    }
}
