package advance;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.List;
import org.junit.jupiter.api.Test;

class RulesTest {
    private static Seed.Person person(String id) {
        return Seed.people().stream().filter(p -> p.id().equals(id)).findFirst().orElseThrow();
    }

    private static Income.Result income(String id) {
        return Income.detect(person(id).txns(), Seed.AS_OF);
    }

    private static List<String> failed(String id) {
        var p = person(id);
        return Policy.LIVE.decide(p.txns(), p.balanceCents(), null, income(id), Seed.AS_OF).checks().stream()
                .filter(c -> !c.passed()).map(Policy.Check::code).toList();
    }

    @Test
    void findsABiweeklyPaycheckAndTheNextPayday() {
        var pay = income("M-1001").pay();
        assertEquals(14, pay.frequencyDays());
        assertEquals(Seed.AS_OF.plusDays(10), pay.nextPay());
        assertTrue(failed("M-1001").isEmpty());
    }

    @Test
    void twoPaychecksAreNotYetAPattern() {
        assertEquals(Income.Status.NOT_FOUND, income("M-1002").status());
        assertTrue(failed("M-1002").contains("PAYCHECK"));
    }

    @Test
    void swingingPayCountsAtItsLowerQuarter() {
        var r = income("M-1003");
        assertEquals(Income.Status.VARIABLE, r.status());
        assertEquals(16_000, r.pay().typicalCents());
    }

    @Test
    void stoppedPayAndOwnTransfersDoNotCount() {
        assertEquals(Income.Status.STOPPED, income("M-1005").status());
        assertEquals(0, income("M-1005").monthlyCents());
        assertEquals(Income.Status.NOT_FOUND, income("M-1006").status());
        assertFalse(income("M-1006").ignored().isEmpty());
    }

    @Test
    void anOverdrawnAccountIsDeclined() {
        assertTrue(failed("M-1004").contains("OVERDRAFT"));
    }

    @Test
    void theSplitNeverCallsChanceAResult() {
        var none = Experiment.difference(0.5, 100, 0.52, 100);
        assertFalse(none.clear());
        assertTrue(Experiment.difference(0.3, 500, 0.5, 500).clear());
        assertTrue(Experiment.verdict(none, new Experiment.Difference(0.1, 0.02, 0.18)).startsWith("Do not ship"));
    }
}
