package ringcheck.shadow;

public class Conflict extends RuntimeException {
    Conflict(String message) {
        super(message);
    }
}
