package dev.loaddesk;

public interface EventLogs {
    EventLog open(int partitions);
}
