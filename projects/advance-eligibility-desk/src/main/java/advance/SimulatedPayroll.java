package advance;

import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import org.springframework.stereotype.Component;

/** Stands in for a third-party payroll API. One member's first call times out, as real calls do. */
@Component
public class SimulatedPayroll implements PayrollProvider {
    private static final Map<String, Record> ON_FILE = Map.of(
            "M-1002", new Record(14, 91_000, Seed.AS_OF.plusDays(5)),
            "M-1003", new Record(7, 46_000, Seed.AS_OF.plusDays(3)),
            "M-1005", new Record(14, 104_000, Seed.AS_OF.plusDays(9)));

    private final Set<String> timedOut = ConcurrentHashMap.newKeySet();

    @Override
    public Optional<Record> lookup(String memberId) {
        if (memberId.equals("M-1005") && timedOut.add(memberId)) throw new TimedOut();
        return Optional.ofNullable(ON_FILE.get(memberId));
    }

    void reset() {
        timedOut.clear();
    }
}
