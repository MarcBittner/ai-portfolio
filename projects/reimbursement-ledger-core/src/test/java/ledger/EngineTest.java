package ledger;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class EngineTest {
    @Autowired
    Engine e;

    @BeforeEach
    void fresh() {
        e.reset();
    }

    ApiError fails(Runnable r) {
        return assertThrows(ApiError.class, r::run);
    }

    @Test
    void unbalancedTransactionIsRefused() {
        ApiError x = fails(() -> e.post("T", "bad", null, null, List.of(new Engine.Line("bank:cash", 100), new Engine.Line("employer:A:funds", -99))));
        assertEquals("UNBALANCED", x.code);
    }

    @Test
    void sameKeySameBodyReplaysAndPostsOnce() {
        Engine.Out a = e.idempotent("k1", "fund|A|1000", () -> e.fund("A", 1000));
        Engine.Out b = e.idempotent("k1", "fund|A|1000", () -> e.fund("A", 1000));
        assertFalse(a.replay());
        assertTrue(b.replay());
        assertEquals(a.json(), b.json());
        assertEquals(-1000, e.balance("employer:A:funds"));
        ApiError x = fails(() -> e.idempotent("k1", "fund|A|2000", () -> e.fund("A", 2000)));
        assertEquals("KEY_REUSED", x.code);
    }

    @Test
    void missingKeyIsRefused() {
        assertEquals("KEY_REQUIRED", fails(() -> e.idempotent(null, "x", () -> Map.of())).code);
    }

    @Test
    void lifecycleKeepsTrialBalanceAtZeroAndRejectsSkippedStates() {
        e.fund("A", 10000);
        String id = (String) e.create("A", "M1", 4200, "premium").get("id");
        assertEquals("ILLEGAL_TRANSITION", fails(() -> e.transition(id, "settle")).code);
        e.transition(id, "approve");
        assertEquals("ILLEGAL_TRANSITION", fails(() -> e.transition(id, "settle")).code);
        e.transition(id, "send");
        e.transition(id, "settle");
        assertEquals("ILLEGAL_TRANSITION", fails(() -> e.transition(id, "cancel")).code);
        assertEquals(0, e.balance("platform:in_flight"));
        assertEquals(-5800, e.balance("employer:A:funds"));
        assertEquals(5800, e.balance("bank:cash"));
        assertTrue((Boolean) e.invariants().get("ok"));
    }

    @Test
    void approvalNeedsFunds() {
        e.fund("A", 1000);
        String id = (String) e.create("A", "M1", 4200, "premium").get("id");
        assertEquals("INSUFFICIENT_FUNDS", fails(() -> e.transition(id, "approve")).code);
    }

    @Test
    void cancelledApprovalPostsAReversalAndFundingReversesOnce() {
        long fund = ((Number) e.fund("A", 10000).get("txnId")).longValue();
        String id = (String) e.create("A", "M1", 4200, "premium").get("id");
        e.transition(id, "approve");
        assertEquals("FUNDS_COMMITTED", fails(() -> e.reverseFunding(fund)).code);
        e.transition(id, "cancel");
        assertEquals(-10000, e.balance("employer:A:funds"));
        assertEquals(0, e.balance("member:M1:payable"));
        e.reverseFunding(fund);
        assertEquals("ALREADY_REVERSED", fails(() -> e.reverseFunding(fund)).code);
        assertTrue((Boolean) e.invariants().get("ok"));
    }

    @Test
    void ledgerEntriesCannotBeEdited() {
        e.fund("A", 10000);
        assertEquals(true, e.tamper().get("blocked"));
        assertEquals(-10000, e.balance("employer:A:funds"));
    }

    @SuppressWarnings("unchecked")
    @Test
    void reconciliationFindsTheBreakAndRerunsDoNotDuplicateIt() {
        e.sampleDay();
        Map<String, Object> clean = e.reconcile("2026-12-20", "clean");
        assertEquals(2, clean.get("matched"));
        assertTrue(((List<?>) clean.get("breaks")).isEmpty());
        Map<String, Object> first = e.reconcile("2026-12-20", "short");
        List<Map<String, Object>> breaks = (List<Map<String, Object>>) first.get("breaks");
        assertEquals(1, breaks.size());
        assertEquals("AMOUNT_DIFF", breaks.get(0).get("kind"));
        assertEquals(-100L, breaks.get(0).get("differenceMinor"));
        assertEquals(1, first.get("newBreaksRecorded"));
        Map<String, Object> again = e.reconcile("2026-12-20", "short");
        assertEquals(0, again.get("newBreaksRecorded"));
        assertEquals(1, again.get("breaksOnFileForRun"));
    }
}
