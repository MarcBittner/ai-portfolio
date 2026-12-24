package demo.budgetmove;

import java.util.ArrayList;
import java.util.List;

/**
 * Stands in for one outside ad system. It keeps its own cap and its own bill, and the desk learns of
 * them only through answers and reports. Requests carry a version, and an older version never
 * replaces a newer one.
 */
final class AdSystem {
    enum Fault { NONE, ANSWER_LOST, NEVER_ARRIVES, ARRIVES_LATE }

    static final int LATE_BY = 10;

    record Request(int version, long cap) {}

    record Spend(long id, int minute, long amount) {}

    private record Delayed(int at, Request request) {}

    final ChannelSetup setup;
    private final int seed;
    private long cap;
    private int version;
    private long billed;
    private Fault next = Fault.NONE;
    private final List<Delayed> delayed = new ArrayList<>();
    private final List<Spend> spends = new ArrayList<>();

    AdSystem(ChannelSetup setup, int seed) {
        this.setup = setup;
        this.seed = seed;
        this.cap = setup.cap();
    }

    AdSystem copy() {
        AdSystem c = new AdSystem(setup, seed);
        c.cap = cap;
        c.version = version;
        c.billed = billed;
        c.next = next;
        c.delayed.addAll(delayed);
        c.spends.addAll(spends);
        return c;
    }

    void failNext(Fault fault) {
        next = fault;
    }

    /** True when the answer came back. False is a timeout: the cap may or may not have changed. */
    boolean setCap(Request r, int now) {
        Fault f = next;
        next = Fault.NONE;
        switch (f) {
            case NEVER_ARRIVES -> { }
            case ARRIVES_LATE -> delayed.add(new Delayed(now + LATE_BY, r));
            default -> apply(r);
        }
        return f == Fault.NONE;
    }

    private void apply(Request r) {
        if (r.version() <= version) return;
        version = r.version();
        cap = r.cap();
    }

    /** Serves ads for one minute and bills them. */
    void serve(int minute) {
        delayed.removeIf(d -> {
            if (d.at() > minute) return false;
            apply(d.request());
            return true;
        });
        long wave = 60 + Math.floorMod(LongMap.mix(seed * 100_003L + minute), 81); // 60 to 140 percent
        long amount = Math.min(setup.perMinute() * wave / 100, setup.worstCase(cap) - billed);
        if (amount <= 0) return;
        billed += amount;
        spends.add(new Spend(seed * 1_000_000L + minute, minute, amount));
    }

    /** Spend of the minutes from (included) to (not included). */
    List<Spend> report(int from, int to) {
        return spends.stream().filter(s -> s.minute() >= from && s.minute() < to).toList();
    }

    long billed() {
        return billed;
    }
}
