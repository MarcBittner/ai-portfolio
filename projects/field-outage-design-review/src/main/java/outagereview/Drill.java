package outagereview;

import java.util.List;

/** The three days every design must live through. */
public enum Drill {
    NORMAL_DAY, CLOUD_UNREACHABLE, DATABASE_DOWN;

    public record Point(int second, long onDevices, long inQueue, long gone) {}

    /**
     * @param catchUpS seconds from the end of the outage until less than a minute of readings waits, or -1
     */
    public record Result(Drill drill, int devices, int outageStartS, int outageEndS, int endS,
                         long lost, long parked, long waitingAtEnd, int catchUpS,
                         long peakRequests, long turnedAway, int peakWorkers, long refusedCalls, long timedOutCalls,
                         List<Point> points) {
        public boolean passes() { return lost == 0 && parked == 0 && catchUpS >= 0; }
    }
}
