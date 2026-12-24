package blindspots.worker;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.time.Duration;
import java.util.List;
import java.util.Set;
import org.junit.jupiter.api.Test;

/** The expected sets were worked out by hand from the sample sources, not copied from a run. */
class CheckerTest {
    private static final String CHAIN = "status == TIMEOUT && method.equals(\"POST\") && !hasKey";

    @Test
    void retryRuleHasSevenGapsBehindGreenTests() {
        Report report = Sample.load("payment-retry").check();
        assertEquals("gaps", report.verdict());
        assertTrue(report.tests().stream().allMatch(Report.TestResult::passed));
        assertEquals(report.codeLines(), report.runLines(), "every changed line is run");
        assertEquals(Set.of(
            "0 => 1",
            "callsMade > MAX_CALLS => callsMade >= MAX_CALLS",
            "status == TIMEOUT || status == 429 => status == 429",
            CHAIN + " => status == TIMEOUT && method.equals(\"POST\")",
            "status == TIMEOUT && method.equals(\"POST\") => status == TIMEOUT",
            "status == TIMEOUT && method.equals(\"POST\") => method.equals(\"POST\")",
            "retryAfterSeconds > 30 => retryAfterSeconds >= 30"), Sample.versions(report, "missed"));
        assertEquals(28, report.versions().size());
    }

    @Test
    void findsTheFifthCall() {
        Report report = Sample.load("payment-retry").check();
        Report.Gap gap = Sample.version(report, "callsMade > MAX_CALLS", "callsMade >= MAX_CALLS").gap();
        assertNotNull(gap);
        assertEquals("4", gap.params().stream().filter(p -> p.name().equals("callsMade")).findFirst().orElseThrow().value());
        assertEquals(new Report.Outcome("returns", "500L"), gap.code());
        assertEquals(new Report.Outcome("returns", "-1L"), gap.other());
    }

    @Test
    void everyGapInTheRetryRuleIsShownByACall() {
        Report report = Sample.load("payment-retry").check();
        for (Report.Version v : report.versions()) {
            if (v.result().equals("missed")) {
                assertNotNull(v.gap(), v.toString());
            }
        }
    }

    @Test
    void saysWhichTestsAlsoPassOnTheOldCode() {
        Report report = Sample.load("payment-retry").check();
        assertEquals(Set.of("stopsAfterTooManyCalls", "stopsOnBadRequest", "doesNotRepeatPaymentWithoutKey",
            "stopsWhenRetryAfterIsTooLong"), Set.copyOf(report.tests().stream()
            .filter(t -> Boolean.TRUE.equals(t.passedBefore())).map(Report.TestResult::name).toList()));
    }

    @Test
    void refundTestsAssertAlmostNothing() {
        Report report = Sample.load("refund-split").check();
        assertEquals(Set.of(
            "0 => 1",
            "refund < 0 => refund <= 0",
            "refund > total => refund >= total",
            "refund < 0 || refund > total => refund > total",
            "refund * price / total => refund * price * total",
            "i < left => i <= left",
            "shares.get(i) + 1 => shares.get(i) - 1",
            "1 => 2",
            "shares.set(i, shares.get(i) + 1); => {}"), Sample.versions(report, "missed"));
        assertEquals(11, report.versions().stream().filter(v -> v.result().equals("missed")).count());
        assertEquals(18, report.versions().size());
    }

    @Test
    void strongTestsAreAcceptedAndOnlyChangedLinesCount() {
        Report report = Sample.load("invoice-vat").check();
        assertEquals("ready", report.verdict());
        assertEquals(Set.of("quantity < 1 => quantity <= 1", "quantity < 1 => false", "quantity >= 10 => quantity > 10",
            "quantity >= 10 => false", "\"0.95\" => \"0.96\""), Sample.versions(report, "noticed"));
        assertEquals(5, report.versions().size());
    }

    @Test
    void redTestStopsTheCheck() {
        Sample s = Sample.load("payment-retry");
        Report report = Sample.check(s.before(), s.after(), s.tests().replace("assertEquals(400,", "assertEquals(401,"));
        assertEquals("red", report.verdict());
        assertEquals(List.of("doublesTheWait"), report.tests().stream().filter(t -> !t.passed()).map(Report.TestResult::name).toList());
        assertTrue(report.versions().isEmpty());
    }

    @Test
    void applyingTheOtherVersionAndPinningItClosesTheGap() {
        Sample s = Sample.load("payment-retry");
        String pinned = s.tests().replaceFirst("\\}\\s*$", """
                @Test
                void fourCallsAreEnough() {
                    assertEquals(-1, RetryRule.waitBeforeNextCall("GET", true, 503, 4, 0));
                }
            }
            """);
        assertEquals("red", Sample.check(s.before(), s.after(), pinned).verdict());
        String fixed = s.after().replace("callsMade > MAX_CALLS", "callsMade >= MAX_CALLS");
        Report report = Sample.check(s.before(), fixed, pinned);
        assertEquals("gaps", report.verdict());
        assertEquals(6, Sample.versions(report, "missed").size());
        assertEquals("noticed", Sample.version(report, "callsMade >= MAX_CALLS", "callsMade > MAX_CALLS").result());
    }

    @Test
    void equalBehaviourIsLeftToAPerson() {
        Report report = Sample.check("", """
            public class Larger {
                static int larger(int a, int b) { return a > b ? a : b; }
            }""", """
            import static org.junit.jupiter.api.Assertions.*;
            import org.junit.jupiter.api.Test;
            class LargerTest {
                @Test void picks() { assertEquals(3, Larger.larger(3, 2)); assertEquals(3, Larger.larger(2, 3)); }
            }""");
        Report.Version v = Sample.version(report, "a > b", "a >= b");
        assertEquals("missed", v.result());
        assertNull(v.gap());
        assertTrue(v.tried() > 0);
        assertEquals("look", report.verdict());
    }

    @Test
    void compileErrorNamesTheFileAndLine() {
        Report report = Sample.check("", "class A {\n  int x() { return \"no\"; }\n}", "class T {}");
        assertEquals("broken", report.verdict());
        assertEquals("code", report.problem().where());
        assertEquals(2, report.problem().line());
        assertEquals("tests", Sample.check("", "class A {}", "class T { B b; }").problem().where());
    }

    @Test
    void emptyAndTestlessInputIsRefusedInWords() {
        assertEquals("code", Sample.check("", "  ", "class T {}").problem().where());
        assertEquals("tests", Sample.check("", "class A { int x() { return 1; } }", "class T {}").problem().where());
    }

    @Test
    void noTimeLeftIsNeverReady() {
        Sample s = Sample.load("invoice-vat");
        Report report = Checker.check(s.before(), s.after(), s.tests(), Duration.ZERO);
        assertEquals("unfinished", report.verdict());
    }

    @Test
    void objectsRecordsEnumsAndExceptionsCanShowAGap() {
        Report report = Sample.check("", """
            package shop;
            public class Quota {
                public enum Plan { FREE, PAID }
                public record Ask(Plan plan, int seats) {}
                private final int limit;
                public Quota(int limit) { this.limit = limit; }
                public String answer(Ask ask) {
                    if (ask.plan() == Plan.FREE && ask.seats() > limit) {
                        throw new IllegalStateException("too many");
                    }
                    return "ok";
                }
            }""", """
            package shop;
            import static org.junit.jupiter.api.Assertions.*;
            import org.junit.jupiter.api.Test;
            class QuotaTest {
                @Test void small() { assertEquals("ok", new Quota(5).answer(new Quota.Ask(Quota.Plan.FREE, 2))); }
                @Test void large() { assertThrows(IllegalStateException.class, () -> new Quota(5).answer(new Quota.Ask(Quota.Plan.FREE, 9))); }
            }""");
        Report.Gap gap = Sample.version(report, "ask.seats() > limit", "ask.seats() >= limit").gap();
        assertEquals("new Quota(5).answer(new Quota.Ask(Quota.Plan.FREE, 5))", gap.call());
        assertEquals("returns", gap.code().kind());
        assertEquals(new Report.Outcome("throws", "IllegalStateException"), gap.other());
    }

    @Test
    void stateLeftByEarlierCallsIsNotADifference() {
        String tests = """
            import static org.junit.jupiter.api.Assertions.*;
            import org.junit.jupiter.api.Test;
            class CounterTest {
                @Test void counts() { assertTrue(Counter.larger(3, 2) > 0); }
            }""";
        Report report = Sample.check("", """
            public class Counter {
                private static int calls;
                static int larger(int a, int b) {
                    calls++;
                    return (a > b ? a : b) + calls;
                }
            }""", tests);
        assertNull(Sample.version(report, "a > b", "a >= b").gap());
        Report.Gap gap = Sample.version(report, "(a > b ? a : b) + calls", "(a > b ? a : b) - calls").gap();
        assertEquals(new Report.Outcome("returns", "4"), gap.code(), "as a fresh test would see it: 3 + 1");
    }

    @Test
    void aCompilerThatGivesUpIsReportedAsSuch() {
        String deep = "class A { int x() { return " + "(".repeat(6000) + "1" + ")".repeat(6000) + "; } }";
        Report report = Sample.check("", deep, "class T {}");
        assertEquals("code", report.problem().where());
        assertTrue(report.problem().message().contains("compiler"), report.toString());
    }
}
