package platform;

import java.util.Map;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicLong;

/** What one job run did. The MiniCluster shares this JVM, so operators report here by run id. */
final class Run {
    static final Map<String, Run> ACTIVE = new ConcurrentHashMap<>();

    final Map<String, Window> sink = new ConcurrentHashMap<>();
    final Set<Integer> late = ConcurrentHashMap.newKeySet();
    final AtomicInteger writes = new AtomicInteger();
    final AtomicInteger checkpoints = new AtomicInteger();
    final AtomicInteger restores = new AtomicInteger();
    final AtomicInteger emitted = new AtomicInteger();
    final AtomicInteger checkpointedOffset = new AtomicInteger();
    final AtomicInteger restoredOffset = new AtomicInteger(-1);
    final AtomicInteger crashedAtOffset = new AtomicInteger(-1);
    final AtomicLong crashedAtNanos = new AtomicLong();
    final AtomicLong recoveredAtNanos = new AtomicLong();
}
