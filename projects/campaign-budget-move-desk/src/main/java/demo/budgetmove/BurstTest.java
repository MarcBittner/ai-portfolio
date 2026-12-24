package demo.budgetmove;

import java.util.ArrayList;
import java.util.List;
import java.util.SplittableRandom;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

/** Books invented spend events from several threads at once, each event more than once and in mixed order. */
final class BurstTest {
    static final int THREADS = 4;
    static final int COPIES = 3;
    static final int MAX_EVENTS = 200_000;

    record Outcome(int events, int deliveries, int threads, int booked, int duplicates, long expected, long total, long millis) {}

    private final Semaphore one = new Semaphore(1);

    Outcome run(int events) {
        if (events < 1 || events > MAX_EVENTS) throw new Refused("Choose between 1 and 200,000 events.");
        if (!myTurn()) throw new Refused(409, "Other visitors are running bursts. Try again in a few seconds.");
        try {
            return book(events);
        } finally {
            one.release();
        }
    }

    private boolean myTurn() {
        try {
            return one.tryAcquire(5, TimeUnit.SECONDS);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            return false;
        }
    }

    private static Outcome book(int events) {
        SplittableRandom random = new SplittableRandom();
        long[] amounts = new long[events];
        long expected = 0;
        for (int i = 0; i < events; i++) expected += amounts[i] = random.nextLong(1, 500);
        int[] order = new int[events * COPIES];
        for (int i = 0; i < order.length; i++) {
            int j = random.nextInt(i + 1);
            order[i] = order[j];
            order[j] = i % events;
        }
        SpendLedger ledger = new SpendLedger(64);
        List<Future<Integer>> parts = new ArrayList<>();
        long start = System.nanoTime();
        try (ExecutorService pool = Executors.newFixedThreadPool(THREADS)) {
            for (int t = 0; t < THREADS; t++) {
                int first = t;
                parts.add(pool.submit(() -> {
                    int duplicates = 0;
                    for (int i = first; i < order.length; i += THREADS) {
                        if (ledger.add(order[i], amounts[order[i]]) == SpendLedger.Result.DUPLICATE) duplicates++;
                    }
                    return duplicates;
                }));
            }
        }
        long millis = (System.nanoTime() - start) / 1_000_000;
        int duplicates = 0;
        try {
            for (Future<Integer> f : parts) duplicates += f.get();
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException(e);
        } catch (ExecutionException e) {
            throw new IllegalStateException(e.getCause());
        }
        return new Outcome(events, order.length, THREADS, ledger.events(), duplicates, expected, ledger.total(), millis);
    }
}
