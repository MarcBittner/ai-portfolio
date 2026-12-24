package switchdesk;

/** The request is fine, but not in the present state. */
public class Conflict extends RuntimeException {
    public Conflict(String message) {
        super(message);
    }
}
