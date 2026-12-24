package blindspots.worker;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeSet;

/** Called from the instrumented classes: counts steps, and in the first run notes lines and arguments. */
public final class Meter {
    static final long TEST_STEPS = 2_000_000;
    static final long CALL_STEPS = 50_000;
    private static final int CALLS_KEPT = 40;
    /** Steps that each unwind a full stack are slow, so the count alone is not enough. */
    private static final long MOST_NANOS = 1_500_000_000L;

    private static long left;
    private static long end;
    private static boolean recording;
    static final Set<Integer> LINES = new TreeSet<>();
    static final Map<String, List<Object[]>> CALLS = new HashMap<>();

    private Meter() {}

    static final class StepLimit extends Error {
        StepLimit() {
            super("too many steps, probably an endless loop", null, false, false);
        }
    }

    static void allow(long steps) {
        left = steps;
        end = System.nanoTime() + MOST_NANOS;
    }

    static void record(boolean on) {
        recording = on;
        if (on) {
            LINES.clear();
            CALLS.clear();
        }
    }

    // Once the limit is reached every further step throws, so code that catches Throwable still ends.
    public static void step() {
        if (--left < 0 || (left & 255) == 0 && System.nanoTime() > end) {
            left = 0;
            throw new StepLimit();
        }
    }

    public static void line(int number) {
        if (recording) {
            LINES.add(number);
        }
    }

    public static void call(String method, Object[] arguments) {
        if (recording) {
            List<Object[]> calls = CALLS.computeIfAbsent(method, k -> new ArrayList<>());
            if (calls.size() < CALLS_KEPT) {
                calls.add(arguments);
            }
        }
    }
}
