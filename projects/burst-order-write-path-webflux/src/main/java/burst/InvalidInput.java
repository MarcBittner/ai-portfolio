package burst;

public class InvalidInput extends RuntimeException {
    final String field;

    InvalidInput(String field, String message) {
        super(message);
        this.field = field;
    }
}
