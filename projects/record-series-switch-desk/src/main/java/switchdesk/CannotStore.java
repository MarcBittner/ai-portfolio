package switchdesk;

/** A value the old system has no way to hold. */
public class CannotStore extends RuntimeException {
    private final String what;

    public CannotStore(String what, String message) {
        super(message);
        this.what = what;
    }

    public String what() {
        return what;
    }
}
