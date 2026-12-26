package org.opentide.cache;

import java.util.HashMap;
import java.util.Map;

/** A small cache whose entries expire. */
public class TimedCache<K, V> {
    private final Map<K, Entry<V>> entries = new HashMap<>();
    private final long lifetimeMillis;

    public TimedCache(long lifetimeMillis) {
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
        long expiresAt = now + lifetimeMillis;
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
