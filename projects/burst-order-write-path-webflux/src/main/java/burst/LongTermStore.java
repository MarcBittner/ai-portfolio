package burst;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

/** Stand-in for a warehouse table: MERGE on order id, or plain append. */
public class LongTermStore {
    private final boolean merge;
    private final Map<String, Long> merged = new HashMap<>();
    private final List<Order> appended = new ArrayList<>();

    public LongTermStore(boolean merge) {
        this.merge = merge;
    }

    public synchronized void write(List<Order> batch) {
        if (merge) batch.forEach(o -> merged.put(o.orderId(), o.cents()));
        else appended.addAll(batch);
    }

    public synchronized int rows() {
        return merge ? merged.size() : appended.size();
    }

    public synchronized long cents() {
        return merge ? merged.values().stream().mapToLong(Long::longValue).sum()
                : appended.stream().mapToLong(Order::cents).sum();
    }

    public synchronized Set<String> orderIds() {
        if (merge) return new HashSet<>(merged.keySet());
        Set<String> ids = new HashSet<>();
        appended.forEach(o -> ids.add(o.orderId()));
        return ids;
    }
}
