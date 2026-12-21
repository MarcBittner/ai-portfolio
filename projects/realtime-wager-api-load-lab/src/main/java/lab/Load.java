package lab;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicLong;

final class Load {
    static final long P99_BUDGET_MICROS = 5_000;

    record Run(String mode, int n, int threads, double seconds, double perSec, long p50Micros, long p99Micros,
               long accepted, long replays, long staleRejected, long expectedAccepted, long expectedReplays,
               long expectedStale, boolean moneyConserved, boolean outcomesMatch) {
        boolean passes() { return outcomesMatch && moneyConserved && p99Micros <= P99_BUDGET_MICROS; }
    }

    private Load() {}

    static Run run(String mode, int n, int threads) {
        Engine e = new Engine("load-secret".getBytes(), System::nanoTime);
        e.setLimit(false);
        e.setNaive(mode.equals("global-lock"));
        String[] tokens = new String[Engine.ACCOUNTS];
        for (int a = 0; a < tokens.length; a++) tokens[a] = e.token(a);
        List<Engine.Wager> reqs = new ArrayList<>(n + n / 10);
        long expAccepted = 0, expReplays = 0, expStale = 0;
        for (int i = 0; i < n; i++) {
            Engine.Market m = e.markets[i % e.markets.length];
            int sel = i % m.selections().length;
            int price = e.snapshot(m.id()).prices()[sel];
            boolean stale = i % 50 == 49;
            Engine.Wager w = new Engine.Wager("k" + i, i % Engine.ACCOUNTS, m.id(), sel, 100, stale ? price + 10 : price);
            reqs.add(w);
            if (stale) expStale++;
            else expAccepted++;
            if (!stale && i % 10 == 0) {
                reqs.add(w);
                expReplays++;
            }
        }
        int total = reqs.size();
        long[] lat = new long[total];
        AtomicInteger next = new AtomicInteger();
        AtomicLong stale = new AtomicLong();
        CountDownLatch done = new CountDownLatch(threads);
        long t0 = System.nanoTime();
        for (int t = 0; t < threads; t++) {
            Thread.ofPlatform().start(() -> {
                int i;
                while ((i = next.getAndIncrement()) < total) {
                    Engine.Wager w = reqs.get(i);
                    long s = System.nanoTime();
                    Engine.Result r = e.place(tokens[w.account()], w);
                    lat[i] = System.nanoTime() - s;
                    if (r.code() == Engine.Code.PRICE_CHANGED) stale.incrementAndGet();
                }
                done.countDown();
            });
        }
        try {
            done.await();
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
        }
        double secs = (System.nanoTime() - t0) / 1e9;
        Arrays.sort(lat);
        Engine.Invariant inv = e.invariant();
        boolean match = e.accepted.sum() == expAccepted && e.replays.sum() == expReplays && stale.get() == expStale
            && inv.stakes() == expAccepted * 100;
        return new Run(mode, total, threads, secs, total / secs, lat[total / 2] / 1000, lat[(int) (total * 0.99)] / 1000,
            e.accepted.sum(), e.replays.sum(), stale.get(), expAccepted, expReplays, expStale, inv.holds(), match);
    }

    record Burst(int sent, int ok, int limited, int okAfterOneSecond) {}

    /** Token bucket on a scratch engine with an injected clock: no sleeping, same answer every run. */
    static Burst burst() {
        AtomicLong clock = new AtomicLong();
        Engine e = new Engine("burst-secret".getBytes(), clock::get);
        String tok = e.token(7);
        int ok = 0, limited = 0;
        for (int i = 0; i < 40; i++) {
            Engine.Result r = e.place(tok, new Engine.Wager("b" + i, 7, "m-nfl-1", 0, 100, 1850));
            if (r.code() == Engine.Code.RATE_LIMITED) limited++;
            else if (r.ok()) ok++;
        }
        clock.addAndGet(1_000_000_000L);
        int after = 0;
        for (int i = 40; i < 80; i++) {
            if (e.place(tok, new Engine.Wager("b" + i, 7, "m-nfl-1", 0, 100, 1850)).ok()) after++;
        }
        return new Burst(40, ok, limited, after);
    }

    record Storm(int submissions, int accepted, int replays, long debited, boolean singleDebit) {}

    /** The same wager submitted by many threads at once, as a client retrying through a flaky network would. */
    static Storm storm(int submissions) {
        Engine e = new Engine("storm-secret".getBytes(), System::nanoTime);
        e.setLimit(false);
        String tok = e.token(3);
        CountDownLatch go = new CountDownLatch(1);
        CountDownLatch done = new CountDownLatch(submissions);
        for (int i = 0; i < submissions; i++) {
            Thread.ofVirtual().start(() -> {
                try {
                    go.await();
                    e.place(tok, new Engine.Wager("same-key", 3, "m-nba-1", 0, 2500, 1910));
                } catch (InterruptedException ex) {
                    Thread.currentThread().interrupt();
                } finally {
                    done.countDown();
                }
            });
        }
        go.countDown();
        try {
            done.await();
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
        }
        long debited = Engine.START_BALANCE - e.balanceOf(3);
        return new Storm(submissions, (int) e.accepted.sum(), (int) e.replays.sum(), debited, debited == 2500 && e.accepted.sum() == 1);
    }
}
