package bench;

/** Something the visitor can fix: the message names it, and the line when there is one. */
public class BadInput extends RuntimeException {
    public BadInput(String message) {
        super(message);
    }

    public BadInput(int line, String message) {
        super("Line " + line + ": " + message);
    }
}
