package repayment;

/** The rule applied before any money is pulled from a member's bank. */
public final class Collection {
    public static final long CUSHION_CENTS = 2000;
    public static final int MAX_RETURNS = 2;

    public enum Action { DEBIT, WAIT_LOW_BALANCE, STOP_TOO_MANY_RETURNS }

    public static Action decide(long balanceCents, long amountCents, int priorReturns) {
        if (priorReturns >= MAX_RETURNS) return Action.STOP_TOO_MANY_RETURNS;
        if (balanceCents < amountCents + CUSHION_CENTS) return Action.WAIT_LOW_BALANCE;
        return Action.DEBIT;
    }

    private Collection() {}
}
