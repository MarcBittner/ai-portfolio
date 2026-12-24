package mergecheck;

/** The bench cannot read this input. The message goes to the reader as it is. */
public class Unsupported extends RuntimeException {
    public Unsupported(String message) {
        super(message, null, false, false);
    }

    public Unsupported(long line, String message) {
        this("Line " + line + ": " + message);
    }
}
