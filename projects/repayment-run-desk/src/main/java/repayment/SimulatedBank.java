package repayment;

import java.util.Map;
import java.util.Optional;
import java.util.concurrent.ConcurrentHashMap;
import org.springframework.stereotype.Component;

@Component
public class SimulatedBank implements Bank {
    private static final Map<String, Long> BALANCES = Map.of(
            "M-3001", 41200L, "M-3002", 3100L, "M-3003", 18800L, "M-3004", 26400L, "M-3005", 9300L, "M-3006", 52700L);

    private final Map<String, Result> received = new ConcurrentHashMap<>();

    @Override
    public long balanceCents(String memberId) {
        return BALANCES.getOrDefault(memberId, 0L);
    }

    @Override
    public Result debit(String key, String memberId, long amountCents) {
        // M-3003: the balance read is stale, so the bank returns the debit.
        Result result = received.computeIfAbsent(key, k -> "M-3003".equals(memberId) ? Result.RETURNED : Result.PAID);
        // M-3004: the bank takes the money and the answer is lost on the way back.
        if ("M-3004".equals(memberId)) throw new TimedOut();
        return result;
    }

    @Override
    public Optional<Result> lookUp(String key) {
        return Optional.ofNullable(received.get(key));
    }

    public int debitsReceived() {
        return received.size();
    }

    public void reset() {
        received.clear();
    }
}
