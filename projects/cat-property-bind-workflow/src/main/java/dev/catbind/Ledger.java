package dev.catbind;

import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicInteger;

/** Simulated payment processor and policy system. Both honour an idempotency key, as a real partner API would. */
public final class Ledger {
    private final Map<String, Integer> charges = new ConcurrentHashMap<>();
    private final Map<String, String> policies = new ConcurrentHashMap<>();
    private final AtomicInteger nextPolicy = new AtomicInteger(1000);
    private final Map<String, Boolean> refunded = new ConcurrentHashMap<>();

    public int charge(String key, int amount) {
        return charges.computeIfAbsent(key, k -> amount);
    }

    public void refund(String key) {
        if (charges.containsKey(key)) refunded.put(key, true);
    }

    public String issue(String key, String county) {
        return policies.computeIfAbsent(key, k -> "HO-" + county.substring(0, 3).toUpperCase() + "-" + nextPolicy.incrementAndGet());
    }

    public Map<String, Object> totals(String key) {
        int charged = charges.getOrDefault(key, 0);
        return Map.of("charged", charged, "refunded", refunded.containsKey(key) ? charged : 0,
                "policies", policies.containsKey(key) ? 1 : 0);
    }

    public void reset() {
        charges.clear();
        policies.clear();
        refunded.clear();
    }
}
