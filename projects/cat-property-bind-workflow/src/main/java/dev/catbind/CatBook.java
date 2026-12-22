package dev.catbind;

import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;

/** Catastrophe exposure per county: capacity in total insured value, reservations, and storm moratoria. */
public final class CatBook {
    public static final Map<String, Long> LIMITS = new LinkedHashMap<>();
    static {
        LIMITS.put("Galveston", 2_000_000L);
        LIMITS.put("Charleston", 6_000_000L);
        LIMITS.put("Wake", 20_000_000L);
    }

    private final Map<String, Long> reserved = new ConcurrentHashMap<>();
    private final Map<String, Long> byKey = new ConcurrentHashMap<>();
    private final Map<String, String> countyByKey = new ConcurrentHashMap<>();
    private final Set<String> moratoria = ConcurrentHashMap.newKeySet();

    public boolean moratorium(String county) { return moratoria.contains(county); }

    public void setMoratorium(String county, boolean on) {
        if (!LIMITS.containsKey(county)) throw new IllegalArgumentException("county is not written");
        if (on) moratoria.add(county); else moratoria.remove(county);
    }

    public synchronized boolean reserve(String key, String county, long tiv) {
        if (byKey.containsKey(key)) return true;
        if (reserved.getOrDefault(county, 0L) + tiv > LIMITS.get(county)) return false;
        reserved.merge(county, tiv, Long::sum);
        byKey.put(key, tiv);
        countyByKey.put(key, county);
        return true;
    }

    public synchronized void release(String key) {
        Long tiv = byKey.remove(key);
        if (tiv != null) reserved.merge(countyByKey.remove(key), -tiv, Long::sum);
    }

    public synchronized Map<String, Object> exposure() {
        Map<String, Object> out = new LinkedHashMap<>();
        LIMITS.forEach((c, limit) -> out.put(c, Map.of("limit", limit, "reserved", reserved.getOrDefault(c, 0L), "moratorium", moratoria.contains(c))));
        return out;
    }

    public synchronized void reset() {
        reserved.clear();
        byKey.clear();
        countyByKey.clear();
        moratoria.clear();
    }
}
