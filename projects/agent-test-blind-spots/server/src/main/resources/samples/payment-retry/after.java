package orders.payments;

/** Decides whether a failed call to the payment partner is made again, and after how long. */
public final class RetryRule {
    public static final long STOP = -1;
    public static final int TIMEOUT = 0;
    private static final int MAX_CALLS = 4;

    private RetryRule() {}

    public static long waitBeforeNextCall(String method, boolean hasKey, int status,
                                          int callsMade, int retryAfterSeconds) {
        if (callsMade > MAX_CALLS) {
            return STOP;
        }
        boolean mayHelp = status == TIMEOUT || status == 429 || status == 503;
        if (!mayHelp) {
            return STOP;
        }
        if (status == TIMEOUT && method.equals("POST") && !hasKey) {
            return STOP;
        }
        if (retryAfterSeconds > 30) {
            return STOP;
        }
        if (retryAfterSeconds > 0) {
            return retryAfterSeconds * 1000L;
        }
        long wait = 200L << (callsMade - 1);
        return Math.min(wait, 500);
    }
}
