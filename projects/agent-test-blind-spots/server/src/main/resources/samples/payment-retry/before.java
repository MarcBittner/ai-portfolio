package orders.payments;

/** Decides whether a failed call to the payment partner is made again, and after how long. */
public final class RetryRule {
    public static final long STOP = -1;

    private RetryRule() {}

    public static long waitBeforeNextCall(String method, boolean hasKey, int status,
                                          int callsMade, int retryAfterSeconds) {
        if (status == 503 && callsMade < 3) {
            return 1000;
        }
        return STOP;
    }
}
