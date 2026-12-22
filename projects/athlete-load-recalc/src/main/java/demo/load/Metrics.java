package demo.load;

import java.util.ArrayDeque;
import java.util.Arrays;
import java.util.Deque;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import org.springframework.stereotype.Component;

/** Latency baselines over the last 100 runs of each operation. */
@Component
public class Metrics {
    public record Baseline(String operation, int runs, double p50, double p95) {}

    private final Map<String, Deque<Double>> samples = new TreeMap<>();

    public synchronized void record(String operation, double millis) {
        Deque<Double> q = samples.computeIfAbsent(operation, k -> new ArrayDeque<>());
        q.add(millis);
        if (q.size() > 100) q.remove();
    }

    public synchronized List<Baseline> baselines() {
        return samples.entrySet().stream().map(e -> {
            double[] v = e.getValue().stream().mapToDouble(Double::doubleValue).sorted().toArray();
            return new Baseline(e.getKey(), v.length, percentile(v, 0.50), percentile(v, 0.95));
        }).toList();
    }

    public synchronized void clear() {
        samples.clear();
    }

    static double percentile(double[] sorted, double p) {
        return sorted[Math.max(0, (int) Math.ceil(p * sorted.length) - 1)];
    }
}
