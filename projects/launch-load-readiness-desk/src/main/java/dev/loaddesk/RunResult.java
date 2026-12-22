package dev.loaddesk;

import java.util.List;

public record RunResult(Design design, int sent, int broken, int redelivered, int stored, int duplicates, int parked,
                        int blocked, int ratePerConsumer, int capacityPerSecond, int launchPerSecond,
                        long backlogAfterOneHour, List<Gate> gates, boolean ready) {
    public record Gate(String name, boolean passed, String finding, String change) {
    }
}
