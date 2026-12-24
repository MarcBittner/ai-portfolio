package outagereview;

/** A file the review needs cannot be read. The review stops here instead of guessing a value. */
public class UnreadableException extends RuntimeException {
    private final String file;
    private final int line;

    public UnreadableException(String file, int line, String message) {
        super(message);
        this.file = file;
        this.line = line;
    }

    public String file() { return file; }

    public int line() { return line; }
}
