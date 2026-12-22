package guard;

import org.junit.jupiter.api.DynamicTest;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.TestFactory;

import java.util.List;
import java.util.stream.Stream;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class GuardTest {
    private static final Policy FIXED = new Policy("OFFICIAL", List.of("XML", "JSON", "TEXT"),
            List.of("SOURCE", "CODEWORD"), Policy.TermMatch.WHOLE_WORD, 8_000, 120);

    @TestFactory
    Stream<DynamicTest> acceptanceScenariosHoldOnTheFixedPolicy() {
        return Acceptance.run(FIXED).stream().map(r -> DynamicTest.dynamicTest(
                "given " + r.given() + " then " + r.then(), () -> assertTrue(r.passed(), r.got())));
    }

    @Test
    void substringMatchingHoldsAnInnocentWord() {
        Message m = new Message("f", "TEXT", "OFFICIAL", "Fuel resources confirmed");
        assertFalse(Guard.check(m, Policy.initial()).release());
        assertTrue(Guard.check(m, FIXED).release());
    }

    @Test
    void stopsAtTheFirstFailedStage() {
        Guard.Verdict v = Guard.check(new Message("f", "XML", "OFFICIAL", "{}"), FIXED);
        assertEquals(List.of("Size", "Type"), v.stages().stream().map(Guard.Stage::name).toList());
    }

    @Test
    void refusesOversizeAndEmptyFiles() {
        assertFalse(Guard.check(new Message("f", "TEXT", "OFFICIAL", "a ".repeat(5_000)), FIXED).release());
        assertFalse(Guard.check(new Message("f", "TEXT", "OFFICIAL", ""), FIXED).release());
    }

    @Test
    void refusesAnUnknownMarking() {
        assertFalse(Guard.check(new Message("f", "TEXT", "PUBLIC", "hello"), FIXED).release());
    }

    @Test
    void checksStayFastUnderLoad() {
        Load.Report r = Load.run(FIXED, 5_000);
        assertEquals(5_000, r.messages());
        assertTrue(r.p95Micros() < 20_000, "p95 was " + r.p95Micros() + " microseconds");
    }
}
