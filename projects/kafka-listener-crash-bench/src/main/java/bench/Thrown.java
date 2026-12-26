package bench;

import java.util.List;
import java.util.Map;

/** An exception inside the code under test, with the part of the Java and Spring class tree that decides about rollback. */
public class Thrown extends RuntimeException {
    static final Map<String, String> PARENT = Map.ofEntries(
            Map.entry("RuntimeException", "Exception"),
            Map.entry("IllegalStateException", "RuntimeException"),
            Map.entry("IllegalArgumentException", "RuntimeException"),
            Map.entry("NullPointerException", "RuntimeException"),
            Map.entry("ArithmeticException", "RuntimeException"),
            Map.entry("ClassCastException", "RuntimeException"),
            Map.entry("UnsupportedOperationException", "RuntimeException"),
            Map.entry("CompletionException", "RuntimeException"),
            Map.entry("KafkaException", "RuntimeException"),
            Map.entry("DataAccessException", "RuntimeException"),
            Map.entry("DataIntegrityViolationException", "DataAccessException"),
            Map.entry("DuplicateKeyException", "DataIntegrityViolationException"),
            Map.entry("EmptyResultDataAccessException", "DataAccessException"),
            Map.entry("IncorrectResultSizeDataAccessException", "DataAccessException"),
            Map.entry("CannotAcquireLockException", "DataAccessException"),
            Map.entry("PessimisticLockingFailureException", "DataAccessException"),
            Map.entry("DataAccessResourceFailureException", "DataAccessException"),
            Map.entry("BadSqlGrammarException", "DataAccessException"),
            Map.entry("UncategorizedSQLException", "DataAccessException"),
            Map.entry("TransactionSystemException", "RuntimeException"),
            Map.entry("ExecutionException", "Exception"),
            Map.entry("InterruptedException", "Exception"),
            Map.entry("TimeoutException", "Exception"),
            Map.entry("IOException", "Exception"),
            Map.entry("Exception", "Throwable"));
    static final List<String> KNOWN = List.copyOf(PARENT.keySet());

    final String type;
    final int line;

    Thrown(String type, String message, int line) {
        super(message);
        this.type = type;
        this.line = line;
    }

    /** A class this bench does not know is taken as a RuntimeException, as most own exceptions are. */
    boolean is(String wanted) {
        for (String t = type; t != null; t = PARENT.getOrDefault(t, t.equals("Throwable") ? null : "RuntimeException")) {
            if (t.equals(wanted)) {
                return true;
            }
        }
        return false;
    }

    boolean unchecked() {
        return is("RuntimeException");
    }

    String describe() {
        return type + (getMessage() == null || getMessage().isBlank() ? "" : ": " + getMessage());
    }
}
