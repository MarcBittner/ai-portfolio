package dev.playcheck;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.math.BigDecimal;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.Executors;
import java.util.stream.IntStream;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.web.server.ResponseStatusException;

@SpringBootTest
class PlayServiceTest {
    @Autowired
    PlayService play;

    @BeforeEach
    void fresh() {
        play.reset();
    }

    private PlayService.Decision bet(String key, String account, String stake, Providers.Fault fault) {
        return play.check(key, account, "NJ", new BigDecimal(stake), fault);
    }

    private BigDecimal open(String id) {
        return play.accounts().stream().filter(a -> a.id().equals(id)).findFirst().orElseThrow().openStake();
    }

    @Test
    void repeatedRequestReturnsTheFirstAnswerAndReservesOnce() {
        var first = bet("k1", "A-1001", "20", Providers.Fault.NONE);
        var again = bet("k1", "A-1001", "20", Providers.Fault.NONE);
        assertEquals(Rules.Verdict.ALLOWED, again.verdict());
        assertTrue(!first.replayed() && again.replayed());
        assertEquals(new BigDecimal("20.00"), open("A-1001"));
        assertThrows(ResponseStatusException.class, () -> bet("k1", "A-1001", "30", Providers.Fault.NONE));
    }

    @Test
    void slowVendorIsRetriedAndADeadOneHoldsTheBet() {
        var slow = bet("k1", "A-1001", "20", Providers.Fault.GEO_SLOW_ONCE);
        assertEquals(Rules.Verdict.ALLOWED, slow.verdict());
        assertTrue(slow.checks().stream().anyMatch(c -> c.detail().contains("try 2")));
        assertEquals(Rules.Verdict.HELD, bet("k2", "A-1001", "20", Providers.Fault.WATCHLIST_DOWN).verdict());
        assertEquals(new BigDecimal("20.00"), open("A-1001"));
    }

    @Test
    void parallelBetsCannotPassTheLimitTogether() throws Exception {
        try (var pool = Executors.newFixedThreadPool(8)) {
            var tasks = IntStream.range(0, 8)
                    .<java.util.concurrent.Callable<Rules.Verdict>>mapToObj(
                            i -> () -> bet(UUID.randomUUID().toString(), "A-1002", "10", Providers.Fault.NONE).verdict())
                    .toList();
            long allowed = 0;
            for (var f : pool.invokeAll(tasks)) if (f.get() == Rules.Verdict.ALLOWED) allowed++;
            assertEquals(3, allowed);
        }
        assertEquals(new BigDecimal("30.00"), open("A-1002"));
    }

    @Test
    void selfExclusionBlocksTheNextBetAndIsPublished() {
        play.selfExclude("A-1001");
        assertEquals(Rules.Verdict.BLOCKED, bet("k1", "A-1001", "5", Providers.Fault.NONE).verdict());
        List<Object> topics = play.events().stream().map(e -> e.get("topic")).toList();
        assertEquals(List.of("play.blocked", "account.self_excluded"), topics);
    }
}
