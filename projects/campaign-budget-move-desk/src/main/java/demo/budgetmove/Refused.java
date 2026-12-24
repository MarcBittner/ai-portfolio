package demo.budgetmove;

/** The person can act on this message. */
final class Refused extends RuntimeException {
    private static final long serialVersionUID = 1L;

    final int status;

    Refused(String message) {
        this(422, message);
    }

    Refused(int status, String message) {
        super(message, null, false, false);
        this.status = status;
    }
}
