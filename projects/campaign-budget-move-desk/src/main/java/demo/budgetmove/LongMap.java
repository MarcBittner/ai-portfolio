package demo.budgetmove;

import java.util.Arrays;

/**
 * Event id to amount, without a boxed object for each entry: about 16 bytes a slot, where a
 * HashMap of Long to Long needs several times that. Open addressing, linear probing, at most
 * two thirds full. Not safe for two threads: SpendLedger holds a lock for each stripe.
 */
final class LongMap {
    static final long ABSENT = Long.MIN_VALUE;

    private long[] keys = new long[64];
    private long[] values = filled(64);
    private int size;

    private static long[] filled(int n) {
        long[] a = new long[n];
        Arrays.fill(a, ABSENT);
        return a;
    }

    /** Stores the pair if the key is new and returns ABSENT, else returns what is already there. */
    long putIfAbsent(long key, long value) {
        if (value == ABSENT) throw new IllegalArgumentException("reserved value");
        if ((size + 1) * 3 > keys.length * 2) grow();
        int i = slot(keys, values, key);
        if (values[i] != ABSENT) return values[i];
        keys[i] = key;
        values[i] = value;
        size++;
        return ABSENT;
    }

    int size() {
        return size;
    }

    private static int slot(long[] keys, long[] values, long key) {
        int mask = keys.length - 1;
        int i = (int) mix(key) & mask;
        while (values[i] != ABSENT && keys[i] != key) i = (i + 1) & mask;
        return i;
    }

    /** Ids from one source count upwards; mixing the bits keeps them from filling neighbouring slots. */
    static long mix(long x) {
        x = (x ^ (x >>> 30)) * 0xbf58476d1ce4e5b9L;
        x = (x ^ (x >>> 27)) * 0x94d049bb133111ebL;
        return x ^ (x >>> 31);
    }

    private void grow() {
        long[] k = new long[keys.length * 2];
        long[] v = filled(k.length);
        for (int j = 0; j < keys.length; j++) {
            if (values[j] == ABSENT) continue;
            int i = slot(k, v, keys[j]);
            k[i] = keys[j];
            v[i] = values[j];
        }
        keys = k;
        values = v;
    }
}
