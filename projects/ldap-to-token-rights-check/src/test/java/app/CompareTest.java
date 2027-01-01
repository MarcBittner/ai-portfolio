package app;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import app.compare.Comparison;
import app.compare.Comparison.Cell;
import app.compare.Comparison.Result;
import java.util.List;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;

class CompareTest {
    static Result listed;
    static Result reached;
    static Result merged;

    @BeforeAll
    static void run() throws Exception {
        try (Comparison comparison = new Comparison(Fixtures.HOME, Fixtures.JARS)) {
            listed = comparison.run("listed", true);
            reached = comparison.run("reached", true);
            merged = comparison.run("merged", true);
        }
    }

    private static Cell cell(Result result, String person, String action, String amount) {
        return result.cells().stream()
                .filter(c -> c.person().equals(person) && c.action().equals(action)
                        && java.util.Objects.equals(c.amount(), amount))
                .findFirst().orElseThrow();
    }

    @Test
    void copyingOnlyListedGroupsTakesOneApprovalAway() {
        assertFalse(listed.passed());
        assertEquals(1, listed.differences().size(), listed.differences().toString());
        Cell lost = listed.differences().get(0);
        assertEquals("East-office adjuster", lost.person());
        assertEquals("10000.00", lost.amount());
        assertEquals("loses", lost.verdict());
        assertEquals("200", lost.before().status());
        assertEquals("403", lost.after().status());
        assertTrue(lost.decidedAt().startsWith("claims/web/PaymentHandler.java:"), lost.decidedAt());
    }

    @Test
    void groupsReachedThroughGroupsGiveTheSameAnswersEverywhere() {
        assertTrue(reached.passed(), reached.differences().toString());
        assertTrue(reached.cells().stream().allMatch(c -> c.verdict().startsWith("same")));
    }

    @Test
    void mergingTheApprovalGroupsGivesMoreAndIsStopped() {
        assertFalse(merged.passed());
        assertTrue(merged.differences().stream().allMatch(c -> c.verdict().equals("gains")),
                merged.differences().toString());
        assertEquals("gains", cell(merged, "Adjuster", "Approve a payment", "50000.00").verdict());
        assertEquals("same-refused", cell(merged, "Adjuster", "Approve a payment", "50000.01").verdict());
    }

    @Test
    void everyPersonTriesEveryActionAndEveryLimit() {
        long people = reached.cells().stream().map(Cell::person).distinct().count();
        long amounts = reached.cells().stream().map(Cell::amount).filter(a -> a != null).distinct().count();
        long plain = reached.cells().stream().filter(c -> c.amount() == null).map(Cell::action).distinct().count();
        assertEquals(6, amounts);
        assertEquals(people * (plain + amounts), reached.cells().size());
        for (String limit : List.of("10000.00", "10000.01", "50000.00", "50000.01", "250000.00", "250000.01")) {
            cell(reached, "Senior adjuster", "Approve a payment", limit);
        }
        assertEquals("same-allowed", cell(reached, "Claims supervisor", "Approve a payment", "250000.00").verdict());
        assertEquals("same-refused", cell(reached, "Claims supervisor", "Approve a payment", "250000.01").verdict());
    }

    @Test
    void theNightlyJobRunsUnderItsOwnIdentityOnBothSides() {
        assertEquals("same-allowed", cell(reached, "Nightly job account", "Run nightly payment posting", null).verdict());
        assertEquals("same-refused", cell(reached, "Claims supervisor", "Run nightly payment posting", null).verdict());
    }

    @Test
    void aPersonRemovedAfterTheTokenWasIssuedIsRefusedByBoth() {
        Cell gone = cell(reached, "Adjuster who left", "Approve a payment", "10000.00");
        assertEquals("401", gone.before().status());
        assertEquals("401", gone.after().status());
    }

    @Test
    void withoutAskingTheIssuerTheRemovedPersonKeepsRightsAndTheReleaseStops() throws Exception {
        try (Comparison comparison = new Comparison(Fixtures.HOME, Fixtures.JARS)) {
            Result result = comparison.run("reached", false);
            assertFalse(result.passed());
            assertTrue(result.differences().stream().allMatch(c -> c.person().equals("Adjuster who left")));
            // Where the person had the right, they still have it; elsewhere only the refusal changes.
            assertTrue(result.differences().stream().anyMatch(c -> c.verdict().equals("gains")));
        }
    }

    @Test
    void badTokensAreRefused() {
        List<String> names = reached.tokenChecks().stream().map(Comparison.TokenCheck::name).toList();
        for (String expected : List.of("Expired token", "Token for another system", "Token from another issuer",
                "Unsigned token", "Token signed with another key", "Token that is not an access token")) {
            assertTrue(names.contains(expected), expected + " missing from " + names);
        }
        for (Comparison.TokenCheck check : reached.tokenChecks()) {
            assertEquals("401", check.after().status(), check.name());
        }
    }
}
