package advance;

import java.time.LocalDate;
import java.util.Optional;

public interface PayrollProvider {
    record Record(int frequencyDays, long netCents, LocalDate nextPay) {}

    class TimedOut extends RuntimeException {}

    /** Empty when the provider has no employer on file for the member. */
    Optional<Record> lookup(String memberId) throws TimedOut;
}
