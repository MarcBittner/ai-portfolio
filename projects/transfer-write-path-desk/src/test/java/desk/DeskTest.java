package desk;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.Map;
import java.util.UUID;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.web.server.ResponseStatusException;

@SpringBootTest
class DeskTest {
    @Autowired Ledger ledger;
    UUID s;
    final Ledger.Request move = new Ledger.Request("A-100", "A-200", 40_000);

    @BeforeAll
    static void database() {
        App.useDatabaseUrl(System.getenv("DATABASE_URL"));
    }

    @BeforeEach
    void open() {
        s = ledger.open();
    }

    @Test
    void aRetryMovesTheMoneyOnce() {
        var first = ledger.transfer(s, "north", "k1", move, false);
        var again = ledger.transfer(s, "north", "k1", move, false);
        assertEquals(first.transferId(), again.transferId());
        assertTrue(again.replayed());
        assertEquals(0, check("movedTwice"));
        assertEquals(60_000, ledger.account(s, "north", "A-100").cents());
    }

    @Test
    void aCrashAfterCommitLosesNoEvent() {
        assertThrows(ResponseStatusException.class, () -> ledger.transfer(s, "north", "k1", move, true));
        assertEquals(1, check("eventsWaiting"));
        ledger.relay(s, true);
        ledger.relay(s, false);
        assertEquals(0, check("eventsLost"));
        assertEquals(0, check("eventsDuplicated"));
        assertEquals(0, check("eventsWaiting"));
    }

    @Test
    void aBurstCannotSpendTheSameMoneyTwice() {
        var answer = ledger.burst(s, "north", move, 8);
        assertEquals(2L, answer.get("accepted"));
        assertEquals(0, check("moneyDriftCents"));
        assertEquals(0, check("accountsOffBooks"));
    }

    @Test
    void anotherFirmsAccountIsNotReadableOrDebitable() {
        assertThrows(ResponseStatusException.class, () -> ledger.account(s, "north", "B-900"));
        assertThrows(ResponseStatusException.class,
                () -> ledger.transfer(s, "north", "k2", new Ledger.Request("B-900", "A-100", 100), false));
    }

    @Test
    void eachSwitchedOffGuardShowsItsHarm() {
        ledger.setGuards(s, new Ledger.Guards(false, false, false, false, false));
        assertThrows(ResponseStatusException.class, () -> ledger.transfer(s, "north", "lost", new Ledger.Request("A-200", "A-100", 100), true));
        assertEquals(1, check("eventsLost"));
        ledger.transfer(s, "north", "k1", move, false);
        ledger.transfer(s, "north", "k1", move, false);
        assertEquals(1, check("movedTwice"));
        ledger.burst(s, "north", new Ledger.Request("A-200", "A-100", 200_000), 8);
        assertTrue(check("accountsOffBooks") > 0);
        assertEquals("harbor", ledger.account(s, "north", "B-900").firm());
    }

    private long check(String name) {
        return ((Number) ((Map<?, ?>) ledger.state(s).get("checks")).get(name)).longValue();
    }
}
