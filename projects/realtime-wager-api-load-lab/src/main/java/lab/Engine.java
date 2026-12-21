package lab;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicReference;
import java.util.concurrent.atomic.LongAdder;
import java.util.concurrent.locks.ReentrantLock;
import java.util.function.LongSupplier;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

/**
 * In-memory wager ledger. Balances and stakes are integer cents, odds are integer thousandths
 * (1950 = 1.950), so money never goes through floating point.
 */
final class Engine {
    static final int ACCOUNTS = 2000;
    static final long START_BALANCE = 500_000;
    static final long MAX_STAKE = 50_000;
    static final int STRIPES = 64;
    static final int BURST = 20;
    static final long REFILL_PER_SEC = 10;

    enum Code { ACCEPTED, REPLAY, PRICE_CHANGED, INSUFFICIENT_FUNDS, STAKE_LIMIT, BAD_TOKEN, RATE_LIMITED, UNKNOWN_MARKET, BAD_REQUEST }

    record Market(String id, String name, String[] selections) {}
    record Snapshot(long version, int[] prices) {}
    record Wager(String key, int account, String market, int selection, long stake, int price) {}
    record Result(Code code, int status, String wagerId, int currentPrice, long balance) {
        boolean ok() { return code == Code.ACCEPTED || code == Code.REPLAY; }
    }

    private final byte[] secret;
    private final LongSupplier nanos;
    final Market[] markets;
    private final ConcurrentHashMap<String, AtomicReference<Snapshot>> books = new ConcurrentHashMap<>();
    private final long[] balance = new long[ACCOUNTS];
    private final long[] staked = new long[ACCOUNTS];
    private final double[] tokens = new double[ACCOUNTS];
    private final long[] lastRefill = new long[ACCOUNTS];
    private final ReentrantLock[] stripes = new ReentrantLock[STRIPES];
    private final ReentrantLock global = new ReentrantLock();
    private final ConcurrentHashMap<String, Result> seen = new ConcurrentHashMap<>();
    final LongAdder accepted = new LongAdder();
    final LongAdder rejected = new LongAdder();
    final LongAdder replays = new LongAdder();
    private volatile boolean naive;
    private volatile boolean limit = true;

    Engine(byte[] secret, LongSupplier nanos) {
        this.secret = secret;
        this.nanos = nanos;
        markets = new Market[] {
            new Market("m-nfl-1", "Home vs Away: moneyline", new String[] {"Home", "Away"}),
            new Market("m-nba-1", "Spread -4.5", new String[] {"Cover", "No cover"}),
            new Market("m-nhl-1", "Total goals 5.5", new String[] {"Over", "Under"}),
            new Market("m-mlb-1", "First to score", new String[] {"Home", "Away", "Neither"}),
        };
        int[][] start = {{1850, 2050}, {1910, 1910}, {1880, 1960}, {1900, 1950, 9000}};
        for (int i = 0; i < markets.length; i++) books.put(markets[i].id(), new AtomicReference<>(new Snapshot(1, start[i])));
        for (int i = 0; i < STRIPES; i++) stripes[i] = new ReentrantLock();
        reset();
    }

    void reset() {
        global.lock();
        try {
            for (int i = 0; i < ACCOUNTS; i++) {
                balance[i] = START_BALANCE;
                staked[i] = 0;
                tokens[i] = BURST;
                lastRefill[i] = nanos.getAsLong();
            }
            seen.clear();
            accepted.reset();
            rejected.reset();
            replays.reset();
        } finally {
            global.unlock();
        }
    }

    void setNaive(boolean v) { naive = v; }

    void setLimit(boolean v) { limit = v; }

    String token(int account) {
        try {
            Mac m = Mac.getInstance("HmacSHA256");
            m.init(new SecretKeySpec(secret, "HmacSHA256"));
            byte[] d = m.doFinal(("acct:" + account).getBytes(StandardCharsets.UTF_8));
            StringBuilder b = new StringBuilder();
            for (int i = 0; i < 12; i++) b.append(String.format("%02x", d[i]));
            return b.toString();
        } catch (Exception e) {
            throw new IllegalStateException(e);
        }
    }

    private boolean tokenOk(int account, String token) {
        if (token == null) return false;
        String want = token(account);
        int diff = want.length() ^ token.length();
        for (int i = 0; i < want.length() && i < token.length(); i++) diff |= want.charAt(i) ^ token.charAt(i);
        return diff == 0;
    }

    Snapshot snapshot(String market) {
        AtomicReference<Snapshot> r = books.get(market);
        return r == null ? null : r.get();
    }

    /** Feed handler: a new immutable snapshot is swapped in; readers never see a half-written price. */
    void tick(String market, int selection, int newPrice) {
        AtomicReference<Snapshot> r = books.get(market);
        if (r == null) return;
        r.updateAndGet(s -> {
            if (selection < 0 || selection >= s.prices().length) return s;
            int[] p = s.prices().clone();
            p[selection] = Math.max(1010, newPrice);
            return new Snapshot(s.version() + 1, p);
        });
    }

    Result place(String token, Wager w) {
        if (!naive) return doPlace(token, w);
        global.lock();
        try {
            return doPlace(token, w);
        } finally {
            global.unlock();
        }
    }

    private Result doPlace(String token, Wager w) {
        if (w.account() < 0 || w.account() >= ACCOUNTS || w.key() == null || w.key().isBlank() || w.key().length() > 64 || w.stake() <= 0)
            return fail(Code.BAD_REQUEST, 400, 0, w.account());
        if (!tokenOk(w.account(), token)) return fail(Code.BAD_TOKEN, 401, 0, -1);
        Snapshot s = snapshot(w.market());
        if (s == null || w.selection() < 0 || w.selection() >= s.prices().length) return fail(Code.UNKNOWN_MARKET, 404, 0, w.account());
        ReentrantLock lock = stripes[w.account() % STRIPES];
        lock.lock();
        try {
            Result prior = seen.get(w.account() + ":" + w.key());
            if (prior != null) {
                replays.increment();
                return new Result(Code.REPLAY, 200, prior.wagerId(), prior.currentPrice(), balance[w.account()]);
            }
            if (limit && !take(w.account())) return fail(Code.RATE_LIMITED, 429, 0, w.account());
            if (w.stake() > MAX_STAKE) return fail(Code.STAKE_LIMIT, 422, 0, w.account());
            int current = snapshot(w.market()).prices()[w.selection()];
            if (current != w.price()) return fail(Code.PRICE_CHANGED, 409, current, w.account());
            if (balance[w.account()] < w.stake()) return fail(Code.INSUFFICIENT_FUNDS, 422, current, w.account());
            balance[w.account()] -= w.stake();
            staked[w.account()] += w.stake();
            Result r = new Result(Code.ACCEPTED, 201, "w-" + w.account() + "-" + w.key(), current, balance[w.account()]);
            seen.put(w.account() + ":" + w.key(), r);
            accepted.increment();
            return r;
        } finally {
            lock.unlock();
        }
    }

    private Result fail(Code c, int status, int price, int account) {
        rejected.increment();
        return new Result(c, status, null, price, account >= 0 && account < ACCOUNTS ? balance[account] : 0);
    }

    private boolean take(int a) {
        long now = nanos.getAsLong();
        tokens[a] = Math.min(BURST, tokens[a] + (now - lastRefill[a]) / 1e9 * REFILL_PER_SEC);
        lastRefill[a] = now;
        if (tokens[a] < 1) return false;
        tokens[a] -= 1;
        return true;
    }

    /** Money is conserved: every cent is either still in a balance or recorded as a stake. */
    record Invariant(long balances, long stakes, long expected, boolean holds, long accepted) {}

    Invariant invariant() {
        global.lock();
        try {
            for (ReentrantLock l : stripes) l.lock();
            try {
                long b = 0, st = 0;
                for (int i = 0; i < ACCOUNTS; i++) {
                    b += balance[i];
                    st += staked[i];
                }
                long expected = (long) ACCOUNTS * START_BALANCE;
                return new Invariant(b, st, expected, b + st == expected, accepted.sum());
            } finally {
                for (ReentrantLock l : stripes) l.unlock();
            }
        } finally {
            global.unlock();
        }
    }

    long balanceOf(int a) {
        ReentrantLock l = stripes[a % STRIPES];
        l.lock();
        try { return balance[a]; } finally { l.unlock(); }
    }

    void refillAll() {
        global.lock();
        try {
            for (int i = 0; i < ACCOUNTS; i++) tokens[i] = BURST;
        } finally {
            global.unlock();
        }
    }
}
