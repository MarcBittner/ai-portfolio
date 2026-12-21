package lab;

import java.util.concurrent.CountDownLatch;
import java.util.concurrent.atomic.AtomicLong;

public final class Tests {
    private static int checks = 0;
    private static int failed = 0;

    private static void check(boolean ok, String name) {
        checks++;
        if (!ok) {
            failed++;
            System.out.println("FAIL " + name);
        }
    }

    private static Engine engine(AtomicLong clock) {
        Engine e = new Engine("test-secret".getBytes(), clock::get);
        return e;
    }

    private static Engine.Wager w(String key, int acct, long stake, int price) {
        return new Engine.Wager(key, acct, "m-nfl-1", 0, stake, price);
    }

    public static void main(String[] args) throws Exception {
        jsonParsing();
        validation();
        stalePriceIsRejectedWithCurrent();
        replayDoesNotConsumeRateLimit();
        rateLimitIsDeterministic();
        retryStormDebitsOnce();
        moneyConservedUnderConcurrency();
        stripedAndGlobalAgree();
        System.out.println(checks + " checks, " + failed + " failed");
        if (failed > 0) System.exit(1);
    }

    static void jsonParsing() {
        var m = Json.parseFlat("{\"a\": \"x\\\"y\", \"n\": 12, \"b\":true}");
        check("x\"y".equals(m.get("a")) && "12".equals(m.get("n")) && "true".equals(m.get("b")), "json flat object");
        for (String bad : new String[] {"", "{", "{\"a\":}", "{\"a\":{}}", "{\"a\":[1]}", "[1]", "{\"a\":\"\\q\"}"}) {
            boolean threw = false;
            try {
                Json.parseFlat(bad);
            } catch (IllegalArgumentException e) {
                threw = true;
            }
            check(threw, "json rejects " + bad);
        }
        check(Json.esc("a\"b\nc").equals("\"a\\\"b\\nc\""), "json escape");
    }

    static void validation() {
        Engine e = engine(new AtomicLong());
        String tok = e.token(1);
        check(e.place("wrong", w("k1", 1, 100, 1850)).code() == Engine.Code.BAD_TOKEN, "bad token 401");
        check(e.place(null, w("k1", 1, 100, 1850)).status() == 401, "missing token 401");
        check(e.place(e.token(2), w("k1", 1, 100, 1850)).code() == Engine.Code.BAD_TOKEN, "token of another account");
        check(e.place(tok, w("k1", 1, 0, 1850)).status() == 400, "zero stake 400");
        check(e.place(tok, w("", 1, 100, 1850)).status() == 400, "blank key 400");
        check(e.place(tok, w("k1", -1, 100, 1850)).status() == 400, "negative account 400");
        check(e.place(tok, new Engine.Wager("k1", 1, "nope", 0, 100, 1850)).status() == 404, "unknown market 404");
        check(e.place(tok, new Engine.Wager("k1", 1, "m-nfl-1", 9, 100, 1850)).status() == 404, "unknown selection 404");
        check(e.place(tok, w("k1", 1, Engine.MAX_STAKE + 1, 1850)).code() == Engine.Code.STAKE_LIMIT, "stake over limit 422");
        check(e.balanceOf(1) == Engine.START_BALANCE, "rejections never debit");
        Engine.Result ok = e.place(tok, w("k2", 1, 100, 1850));
        check(ok.code() == Engine.Code.ACCEPTED && ok.balance() == Engine.START_BALANCE - 100, "accepted debits once");
        AtomicLong c = new AtomicLong();
        Engine e2 = engine(c);
        e2.setLimit(false);
        String t2 = e2.token(5);
        for (int i = 0; i < 10; i++) e2.place(t2, w("f" + i, 5, Engine.MAX_STAKE, 1850));
        check(e2.place(t2, w("over", 5, Engine.MAX_STAKE, 1850)).code() == Engine.Code.INSUFFICIENT_FUNDS, "insufficient funds 422");
    }

    static void stalePriceIsRejectedWithCurrent() {
        Engine e = engine(new AtomicLong());
        String tok = e.token(1);
        e.tick("m-nfl-1", 0, 1900);
        Engine.Result r = e.place(tok, w("s1", 1, 100, 1850));
        check(r.code() == Engine.Code.PRICE_CHANGED && r.status() == 409 && r.currentPrice() == 1900, "stale price 409 with current price");
        check(e.balanceOf(1) == Engine.START_BALANCE, "stale price never debits");
        check(e.place(tok, w("s1", 1, 100, 1900)).code() == Engine.Code.ACCEPTED, "same key accepted at the current price");
        e.tick("m-nfl-1", 0, 5);
        check(e.snapshot("m-nfl-1").prices()[0] == 1010, "odds floor at 1.010");
    }

    static void replayDoesNotConsumeRateLimit() {
        AtomicLong c = new AtomicLong();
        Engine e = engine(c);
        String tok = e.token(4);
        check(e.place(tok, w("r1", 4, 100, 1850)).code() == Engine.Code.ACCEPTED, "first submit accepted");
        for (int i = 0; i < 100; i++) {
            Engine.Result r = e.place(tok, w("r1", 4, 100, 1850));
            if (r.code() != Engine.Code.REPLAY) {
                check(false, "replay " + i + " returned " + r.code());
                return;
            }
        }
        check(e.balanceOf(4) == Engine.START_BALANCE - 100, "100 replays debit nothing");
        check(e.place(tok, w("r2", 4, 100, 1850)).code() == Engine.Code.ACCEPTED, "replays left the bucket intact");
    }

    static void rateLimitIsDeterministic() {
        Load.Burst b = Load.burst();
        check(b.ok() == Engine.BURST && b.limited() == 40 - Engine.BURST, "burst allows exactly the bucket size");
        check(b.okAfterOneSecond() == Engine.REFILL_PER_SEC, "one second refills the configured rate");
        AtomicLong c = new AtomicLong();
        Engine e = engine(c);
        String tok = e.token(9);
        for (int i = 0; i < Engine.BURST; i++) e.place(tok, w("a" + i, 9, 100, 1850));
        Engine.Result lim = e.place(tok, w("late", 9, 100, 1850));
        check(lim.status() == 429 && e.balanceOf(9) == Engine.START_BALANCE - Engine.BURST * 100L, "limited wager is not debited");
        c.addAndGet(100_000_000L);
        check(e.place(tok, w("late", 9, 100, 1850)).ok(), "a limited key succeeds when retried later");
    }

    static void retryStormDebitsOnce() {
        Load.Storm s = Load.storm(200);
        check(s.singleDebit() && s.accepted() == 1 && s.replays() == 199, "200 concurrent retries debit once");
    }

    static void moneyConservedUnderConcurrency() throws Exception {
        Engine e = engine(new AtomicLong());
        e.setLimit(false);
        int threads = 32, per = 2000;
        CountDownLatch done = new CountDownLatch(threads);
        for (int t = 0; t < threads; t++) {
            final int id = t;
            Thread.ofPlatform().start(() -> {
                for (int i = 0; i < per; i++) {
                    int acct = (id * 7 + i) % 50;
                    e.place(e.token(acct), new Engine.Wager("t" + id + "-" + i, acct, "m-nhl-1", i % 2, 1000 + i % 7, i % 5 == 0 ? 1 : (i % 2 == 0 ? 1880 : 1960)));
                }
                done.countDown();
            });
        }
        done.await();
        Engine.Invariant inv = e.invariant();
        check(inv.holds(), "balances + stakes equal the starting total");
        check(e.accepted.sum() + e.rejected.sum() == (long) threads * per, "every request is accepted or rejected exactly once");
    }

    static void stripedAndGlobalAgree() {
        Load.Run a = Load.run("striped", 6000, 4);
        Load.Run b = Load.run("global-lock", 6000, 4);
        check(a.outcomesMatch() && b.outcomesMatch(), "both lock designs hit every expected count");
        check(a.accepted() == b.accepted() && a.replays() == b.replays() && a.staleRejected() == b.staleRejected(), "lock designs agree on outcomes");
        check(a.moneyConserved() && b.moneyConserved(), "money conserved in both designs");
    }
}
