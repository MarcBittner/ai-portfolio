package repayment;

import java.util.Optional;

/** The third-party bank connection. */
public interface Bank {
    enum Result { PAID, RETURNED }

    class TimedOut extends RuntimeException {}

    long balanceCents(String memberId);

    Result debit(String idempotencyKey, String memberId, long amountCents);

    /** What the bank did with a debit it may or may not have received. */
    Optional<Result> lookUp(String idempotencyKey);
}
