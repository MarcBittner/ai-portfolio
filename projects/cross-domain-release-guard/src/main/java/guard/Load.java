package guard;

import java.util.Arrays;

/** Times the content checks alone: no database, no network. */
public final class Load {

    public record Report(int messages, int released, long perSecond, double p50Micros, double p95Micros, double p99Micros) {}

    private Load() {}

    public static Report run(Policy p, int n) {
        long[] nanos = new long[n];
        int released = 0;
        long start = System.nanoTime();
        for (int i = 0; i < n; i++) {
            Message m = Acceptance.SCENARIOS.get(i % Acceptance.SCENARIOS.size()).message();
            long t = System.nanoTime();
            if (Guard.check(m, p).release()) released++;
            nanos[i] = System.nanoTime() - t;
        }
        long total = System.nanoTime() - start;
        Arrays.sort(nanos);
        return new Report(n, released, Math.round(n * 1e9 / total),
                nanos[n / 2] / 1e3, nanos[n * 95 / 100] / 1e3, nanos[n * 99 / 100] / 1e3);
    }
}
