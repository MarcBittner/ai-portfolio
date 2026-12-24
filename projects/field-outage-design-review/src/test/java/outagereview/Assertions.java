package outagereview;

import java.util.Objects;

final class Assertions {
    static void assertTrue(boolean condition, String message) { if (!condition) throw new AssertionError(message); }

    static void assertTrue(boolean condition) { assertTrue(condition, "expected true"); }

    static void assertFalse(boolean condition) { assertTrue(!condition, "expected false"); }

    static void assertEquals(Object expected, Object actual) {
        assertTrue(Objects.equals(expected, actual), "expected <" + expected + "> but was <" + actual + ">");
    }

    static void assertEquals(long expected, long actual) {
        assertTrue(expected == actual, "expected <" + expected + "> but was <" + actual + ">");
    }

    static void assertEquals(double expected, double actual, double delta) {
        assertTrue(Math.abs(expected - actual) <= delta, "expected <" + expected + "> but was <" + actual + ">, allowed " + delta);
    }

    static void assertEquals(double expected, double actual) { assertEquals(expected, actual, 0); }

    static void assertContains(String text, String part) {
        assertTrue(text.contains(part), "<" + part + "> not found in <" + text + ">");
    }

    interface Action { void run() throws Exception; }

    static <T extends Throwable> T assertThrows(Class<T> type, Action action) {
        try {
            action.run();
        } catch (Throwable t) {
            if (type.isInstance(t)) return type.cast(t);
            throw new AssertionError("expected " + type.getSimpleName() + " but got " + t, t);
        }
        throw new AssertionError("expected " + type.getSimpleName() + " but nothing was thrown");
    }

    private Assertions() {}
}
