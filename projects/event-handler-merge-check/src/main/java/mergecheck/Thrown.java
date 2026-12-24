package mergecheck;

import java.util.HashMap;
import java.util.Map;

/** An exception inside the handler that is being read. */
final class Thrown extends RuntimeException {
    private static final Map<String, String> PARENT = new HashMap<>();

    static {
        String[] lines = {
            "Throwable>Exception>RuntimeException>IllegalStateException", "RuntimeException>IllegalArgumentException>NumberFormatException", "RuntimeException>NullPointerException",
            "RuntimeException>ArithmeticException", "RuntimeException>NoSuchElementException", "RuntimeException>IndexOutOfBoundsException", "RuntimeException>UnsupportedOperationException", "RuntimeException>NestedRuntimeException",
            "NestedRuntimeException>DataAccessException>NonTransientDataAccessException>DataIntegrityViolationException>DuplicateKeyException",
            "NonTransientDataAccessException>IncorrectResultSizeDataAccessException>EmptyResultDataAccessException", "NonTransientDataAccessException>IncorrectResultSetColumnCountException", "NonTransientDataAccessException>BadSqlGrammarException",
            "DataAccessException>TransientDataAccessException>QueryTimeoutException", "TransientDataAccessException>ConcurrencyFailureException>PessimisticLockingFailureException>CannotAcquireLockException",
            "ConcurrencyFailureException>OptimisticLockingFailureException", "NestedRuntimeException>TransactionException>TransactionSystemException", "TransactionException>UnexpectedRollbackException",
            "NestedRuntimeException>KafkaException", "DataAccessException>UncategorizedSQLException", "IllegalStateException>CompletionException", "Exception>ExecutionException", "Exception>InterruptedException", "Exception>TimeoutException", "Exception>IOException",
        };
        for (String l : lines) {
            String[] p = l.split(">");
            for (int i = 1; i < p.length; i++) PARENT.put(p[i], p[i - 1]);
        }
        PARENT.put("CompletionException", "RuntimeException");
    }

    final String type;
    final Map<String, Source.Type> own;

    Thrown(String type, String message, Map<String, Source.Type> own) {
        super(message, null, false, false);
        this.type = type;
        this.own = own;
    }

    static boolean known(String type) {
        return type.equals("Throwable") || PARENT.containsKey(type);
    }

    private static String parent(String type, Map<String, Source.Type> own) {
        Source.Type t = own.get(type);
        return t != null ? t.parent() : PARENT.get(type);
    }

    static boolean is(String type, String wanted, Map<String, Source.Type> own) {
        int steps = 0;
        for (String t = type; t != null && steps++ < 20; t = parent(t, own)) if (t.equals(wanted)) return true;
        return false;
    }

    boolean is(String wanted) {
        return is(type, wanted, own);
    }

    @Override
    public String toString() {
        return type + (getMessage() == null ? "" : ": " + getMessage());
    }
}
