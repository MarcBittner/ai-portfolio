package desk;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.time.Instant;
import java.util.Set;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.web.server.ResponseStatusException;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class DeskTest {
    @Autowired
    DeskService desk;

    @BeforeEach
    void reset() {
        desk.reset();
    }

    private static Facts facts(int rating, int income, int dependents) {
        return new Facts(rating, false, false, false, 0, false, income, dependents);
    }

    @Test
    void exactlyFiftyIsGroupOneOnlyOnceFixed() {
        assertEquals(2, EligibilityRules.decide(facts(50, 60_000, 0), Set.of()).group());
        assertEquals(1, EligibilityRules.decide(facts(50, 60_000, 0), Set.of(Area.RATING_50)).group());
    }

    @Test
    void soapRoundTripKeepsEveryFact() {
        Facts f = new Facts(20, true, true, false, 4, true, 41_000, 2);
        assertEquals(f, Soap.readRequest(Soap.request(f)));
        assertThrows(IllegalArgumentException.class, () -> Soap.readRequest("<!DOCTYPE x><x/>"));
    }

    @Test
    void cutoverIsBlockedUntilEveryDifferenceIsResolved() {
        var before = desk.state();
        assertEquals(3, before.open());
        assertThrows(ResponseStatusException.class, () -> desk.route(true));
        assertThrows(ResponseStatusException.class, () -> desk.resolve(Area.DEPENDENTS, false, " "));
        assertThrows(ResponseStatusException.class, () -> desk.resolve(Area.RATING_50, false, "keep"));
        desk.resolve(Area.RATING_50, true, null);
        desk.resolve(Area.COMBAT_WINDOW, true, null);
        desk.resolve(Area.DEPENDENTS, false, "Policy raises the limit per dependent");
        desk.route(true);
        var after = desk.state();
        assertEquals(0, after.open());
        assertEquals(true, after.routedToNew());
        assertEquals(before.total() - after.differences().stream()
                .filter(d -> d.area() == Area.DEPENDENTS).findFirst().orElseThrow().affected(), after.matching());
    }

    @Test
    void eventsParkAfterThreeFailuresAndReplay() {
        var e = new OutboxEvent("k", "s");
        Instant now = Instant.now();
        e.attempt(false, now);
        e.attempt(false, now);
        e.attempt(false, now);
        assertEquals(OutboxEvent.Status.PARKED, e.status);
        e.replay(now);
        e.attempt(true, now);
        assertEquals(OutboxEvent.Status.DELIVERED, e.status);
    }
}
