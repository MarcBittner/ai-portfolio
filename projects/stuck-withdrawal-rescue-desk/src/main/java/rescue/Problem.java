package rescue;

/** A refusal the reader is meant to see. code tells the screen what kind it is. */
public class Problem extends RuntimeException {
    public final int status;
    public final String code;

    public Problem(int status, String code, String message) {
        super(message);
        this.status = status;
        this.code = code;
    }

    static Problem invalid(String message) { return new Problem(422, "invalid", message); }

    static Problem nodeSilent() {
        return new Problem(424, "node-silent", "The Ethereum node did not answer. Load the page again. If it stays silent, Reset sample data starts a new node.");
    }
}
