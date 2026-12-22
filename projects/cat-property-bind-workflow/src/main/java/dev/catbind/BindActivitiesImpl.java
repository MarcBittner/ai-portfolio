package dev.catbind;

import io.temporal.activity.Activity;
import io.temporal.failure.ApplicationFailure;

public class BindActivitiesImpl implements BindActivities {
    private final CatBook book;
    private final Ledger ledger;

    public BindActivitiesImpl(CatBook book, Ledger ledger) {
        this.book = book;
        this.ledger = ledger;
    }

    @Override
    public void checkMoratorium(Model.BindInput in) {
        if (book.moratorium(in.quote().county()))
            throw ApplicationFailure.newNonRetryableFailure("binding is suspended in " + in.quote().county() + ": named storm moratorium", "Moratorium");
    }

    @Override
    public void reserveCapacity(Model.BindInput in) {
        if (!book.reserve(in.key(), in.quote().county(), in.quote().dwellingLimit()))
            throw ApplicationFailure.newNonRetryableFailure("no catastrophe capacity left in " + in.quote().county(), "Capacity");
    }

    @Override
    public void releaseCapacity(String key) {
        book.release(key);
    }

    @Override
    public int takePayment(Model.BindInput in) {
        int charged = ledger.charge(in.key(), in.quote().premium());
        if (in.fault() == Model.Fault.STORM_NAMED_MID_BIND) book.setMoratorium(in.quote().county(), true);
        if (in.fault() == Model.Fault.PAYMENT_TIMEOUT_AFTER_CHARGE && attempt() == 1)
            throw new IllegalStateException("payment processor timed out after taking the money");
        return charged;
    }

    @Override
    public void refundPayment(String key) {
        ledger.refund(key);
    }

    @Override
    public String issuePolicy(Model.BindInput in) {
        if (in.fault() == Model.Fault.POLICY_SYSTEM_OUTAGE && attempt() < 3)
            throw new IllegalStateException("policy system returned 503");
        if (in.fault() == Model.Fault.POLICY_SYSTEM_REJECTS)
            throw ApplicationFailure.newNonRetryableFailure("policy system rejected the risk: open claim on the property", "Rejected");
        return ledger.issue(in.key(), in.quote().county());
    }

    private static int attempt() {
        return Activity.getExecutionContext().getInfo().getAttempt();
    }
}
