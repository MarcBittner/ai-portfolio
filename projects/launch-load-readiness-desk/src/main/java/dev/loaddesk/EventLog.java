package dev.loaddesk;

import java.util.List;

/** A partitioned log read with at-least-once delivery: what is not committed is delivered again. */
public interface EventLog extends AutoCloseable {
    void send(int partition, String deviceId, String payload);

    void flush();

    /** Next records of one partition, at most max. Empty means the partition is drained. */
    List<String> poll(int partition, int max);

    void commit(int partition);

    /** A consumer restarting: reading resumes from the last committed offset. */
    void restart(int partition);

    @Override
    void close();
}
