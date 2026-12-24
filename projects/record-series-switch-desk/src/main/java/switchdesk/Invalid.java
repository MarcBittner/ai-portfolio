package switchdesk;

/** The request itself is wrong. */
public class Invalid extends RuntimeException {
    public Invalid(String message) {
        super(message);
    }
}
