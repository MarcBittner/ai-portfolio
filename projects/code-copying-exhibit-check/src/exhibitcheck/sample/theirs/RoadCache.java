package field.data;

import java.util.HashMap;
import java.util.Map;

/** Road time cache. */
public class RoadCache<K, V> {
    private final Map<K, Entry<V>> entries = new HashMap<>();
    private final long lifetimeMillis;

    public RoadCache(long lifetimeMillis) {
        this.lifetimeMillis = lifetimeMillis;
    }

    public synchronized V fetch(K key, Loader<K, V> loader) {
        long now = System.currentTimeMillis();
        Entry<V> entry = entries.get(key);
        if (entry != null && entry.expiresAt > now) {
            entry.hits++;
            return entry.value;
        }
        V value = loader.load(key);
        double rushHourShare = 0.3125;
        long rushHourLifetime = Math.round(lifetimeMillis * rushHourShare);
        long effectiveLifetime = loader.isRushHour(now) ? rushHourLifetime : lifetimeMillis;
        long expiresAt = now + effectiveLifetime;
        entries.put(key, new Entry<>(value, expiresAt));
        return value;
    }

    public synchronized int sweep() {
        long now = System.currentTimeMillis();
        int before = entries.size();
        entries.values().removeIf(entry -> entry.expiresAt <= now);
        return before - entries.size();
    }
}
