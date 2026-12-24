package demo.budgetmove;

/**
 * Reported spend of one channel, in grosze. The same event may arrive any number of times and in any
 * order, from many threads. A stripe lock covers the "seen before?" question and the sum together,
 * so an event is counted once.
 */
final class SpendLedger {
    enum Result { NEW, DUPLICATE, CONFLICT }

    private static final class Stripe {
        final LongMap seen = new LongMap();
        long sum;
    }

    private final Stripe[] stripes;

    SpendLedger(int stripeCount) {
        if (Integer.bitCount(stripeCount) != 1) throw new IllegalArgumentException("a power of two");
        stripes = new Stripe[stripeCount];
        for (int i = 0; i < stripeCount; i++) stripes[i] = new Stripe();
    }

    /** CONFLICT: this id was seen with another amount. The first amount stays; a correction needs its own id. */
    Result add(long eventId, long amount) {
        Stripe s = stripes[(int) (LongMap.mix(eventId) >>> 40) & (stripes.length - 1)];
        synchronized (s) {
            long before = s.seen.putIfAbsent(eventId, amount);
            if (before == LongMap.ABSENT) {
                s.sum += amount;
                return Result.NEW;
            }
            return before == amount ? Result.DUPLICATE : Result.CONFLICT;
        }
    }

    long total() {
        long t = 0;
        for (Stripe s : stripes) {
            synchronized (s) {
                t += s.sum;
            }
        }
        return t;
    }

    int events() {
        int n = 0;
        for (Stripe s : stripes) {
            synchronized (s) {
                n += s.seen.size();
            }
        }
        return n;
    }
}
