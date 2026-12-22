package dev.loaddesk;

import java.util.ArrayList;
import java.util.List;

/** Stands in for a broker when KAFKA_BOOTSTRAP is not set. */
public class MemoryLog implements EventLog {
    private final List<List<String>> partitions = new ArrayList<>();
    private final int[] position;
    private final int[] committed;

    public MemoryLog(int count) {
        for (int i = 0; i < count; i++) partitions.add(new ArrayList<>());
        position = new int[count];
        committed = new int[count];
    }

    @Override
    public void send(int partition, String deviceId, String payload) {
        partitions.get(partition).add(payload);
    }

    @Override
    public void flush() {
    }

    @Override
    public List<String> poll(int partition, int max) {
        List<String> all = partitions.get(partition);
        int from = position[partition];
        int to = Math.min(all.size(), from + max);
        position[partition] = to;
        return List.copyOf(all.subList(from, to));
    }

    @Override
    public void commit(int partition) {
        committed[partition] = position[partition];
    }

    @Override
    public void restart(int partition) {
        position[partition] = committed[partition];
    }

    @Override
    public void close() {
    }
}
