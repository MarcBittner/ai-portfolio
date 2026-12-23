package desk;

import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentLinkedQueue;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

/**
 * Runs detection on several threads. Every event of one identity goes to the same single-thread lane,
 * so per-identity order is kept without locks on the detector state.
 */
public final class Pipeline {
    private Pipeline() {
    }

    public static List<Finding> run(List<Event> events, Map<String, Identity> directory, Rules rules, int lanes) {
        var found = new ConcurrentLinkedQueue<Finding>();
        var detectors = new ConcurrentHashMap<String, Detector>();
        var pool = new ArrayList<ExecutorService>(lanes);
        for (int i = 0; i < lanes; i++) {
            pool.add(Executors.newSingleThreadExecutor());
        }
        try {
            for (var e : events) {
                pool.get(Math.floorMod(e.identity().hashCode(), lanes)).execute(() -> found.addAll(
                        detectors.computeIfAbsent(e.identity(), id -> new Detector(directory.get(id), rules)).accept(e)));
            }
            for (var lane : pool) {
                lane.shutdown();
                if (!lane.awaitTermination(120, TimeUnit.SECONDS)) {
                    throw new IllegalStateException("Replay did not finish in time.");
                }
            }
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException("Replay interrupted.", ex);
        } finally {
            pool.forEach(ExecutorService::shutdownNow);
        }
        var sorted = new ArrayList<>(found);
        sorted.sort(Comparator.comparingInt(Finding::minute).thenComparing(Finding::id));
        return sorted;
    }
}
