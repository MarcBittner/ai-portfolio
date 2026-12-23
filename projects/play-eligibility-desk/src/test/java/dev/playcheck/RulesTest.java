package dev.playcheck;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.math.BigDecimal;
import org.junit.jupiter.api.Test;

class RulesTest {
    private final Account good = new Account("A-1", "x", "NJ", 30, "VERIFIED", true, true, false,
            new BigDecimal("100"), new BigDecimal("40"), new BigDecimal("10"));
    private final Providers.Call<String> nj = new Providers.Call<>("NJ", 1, true);
    private final Providers.Call<Boolean> clear = new Providers.Call<>(false, 1, true);

    private Rules.Verdict run(Providers.Call<String> geo, Providers.Call<Boolean> watch, String stake) {
        return Rules.verdict(Rules.evaluate(good, geo, watch, new BigDecimal(stake)));
    }

    @Test
    void openStakesCountAgainstTheLossLimit() {
        assertEquals(Rules.Verdict.ALLOWED, run(nj, clear, "50.00"));
        assertEquals(Rules.Verdict.BLOCKED, run(nj, clear, "50.01"));
    }

    @Test
    void unlicensedStateIsBlocked() {
        assertEquals(Rules.Verdict.BLOCKED, run(new Providers.Call<>("UT", 1, true), clear, "5"));
    }

    @Test
    void missingVendorAnswerHoldsButNeverHidesAKnownFailure() {
        Providers.Call<String> noGeo = new Providers.Call<>(null, 3, false);
        assertEquals(Rules.Verdict.HELD, run(noGeo, clear, "5"));
        assertEquals(Rules.Verdict.BLOCKED, run(noGeo, clear, "500"));
    }
}
