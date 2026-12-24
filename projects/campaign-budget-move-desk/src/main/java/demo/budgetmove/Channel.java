package demo.budgetmove;

import java.util.ArrayList;
import java.util.List;

/** The desk's own picture of one channel: what it has reported, and each cap that may still count. */
final class Channel {
    static final int OPEN = Integer.MAX_VALUE;

    /** until is the minute from which this cap is surely no longer in force, or OPEN. */
    record Ceiling(long cap, int since, int until, boolean confirmed) {
        boolean inForce() {
            return until == OPEN;
        }
    }

    final ChannelSetup setup;
    final SpendLedger ledger = new SpendLedger(4);
    private final List<Ceiling> ceilings = new ArrayList<>();
    private int version;
    private int reportedThrough;
    private AdSystem.Request open;
    private int askedAt;
    private long disputed;
    private long credits;

    Channel(ChannelSetup setup) {
        this.setup = setup;
        ceilings.add(new Ceiling(setup.cap(), 0, OPEN, true));
    }

    /**
     * The most this channel can bill, judging only by what is known. A cap that was replaced still
     * counts until the reports cover the minute it ended, because spend made under it may not have
     * been reported yet.
     */
    long worstCase() {
        long most = spent();
        for (Ceiling c : ceilings) most = Math.max(most, setup.worstCase(c.cap()));
        return most;
    }

    /**
     * Spend that used up the cap. A credit lowers the booked spend, but the ad system measures its cap
     * against what it served, so a credit never makes room for a move.
     */
    long spent() {
        return ledger.total() + credits + disputed;
    }

    void credit(long amount) {
        credits += amount;
    }

    /** The cap of the last confirmed answer. */
    long confirmedCap() {
        for (int i = ceilings.size() - 1; i >= 0; i--) {
            if (ceilings.get(i).inForce() && ceilings.get(i).confirmed()) return ceilings.get(i).cap();
        }
        throw new IllegalStateException("no confirmed cap");
    }

    /** What to send so that the cap becomes this. It counts from now on, before any answer. */
    AdSystem.Request request(long cap, int now) {
        open = new AdSystem.Request(++version, cap);
        askedAt = now;
        ceilings.add(new Ceiling(cap, now, OPEN, false));
        return open;
    }

    /** The channel answered the newest request, so no other cap can come into force any more. */
    void confirmed(int now) {
        long cap = open.cap();
        open = null;
        ceilings.replaceAll(c -> c.inForce() ? new Ceiling(c.cap(), c.since(), now, c.confirmed()) : c);
        ceilings.add(new Ceiling(cap, now, OPEN, true));
        forget();
    }

    void reportsCover(int minute) {
        reportedThrough = Math.max(reportedThrough, minute);
        forget();
    }

    private void forget() {
        ceilings.removeIf(c -> !c.inForce() && c.until() <= reportedThrough);
    }

    AdSystem.Request open() {
        return open;
    }

    int askedAt() {
        return askedAt;
    }

    void dispute(long amount) {
        disputed += amount;
    }

    int reportedThrough() {
        return reportedThrough;
    }

    /** The minute the reports have to reach before a replaced, larger cap stops counting, or -1. */
    int waitsForReport() {
        long now = setup.worstCase(confirmedCap());
        int wait = -1;
        for (Ceiling c : ceilings) {
            if (!c.inForce() && setup.worstCase(c.cap()) > now) wait = Math.max(wait, c.until());
        }
        return wait;
    }

    List<Ceiling> ceilings() {
        return List.copyOf(ceilings);
    }
}
