package orders.payments;

import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class RetryRuleTest {
    @Test
    void waitsBeforeTheSecondCall() {
        assertEquals(200, RetryRule.waitBeforeNextCall("GET", true, 503, 1, 0));
    }

    @Test
    void doublesTheWait() {
        assertEquals(400, RetryRule.waitBeforeNextCall("GET", true, 503, 2, 0));
    }

    @Test
    void capsTheWait() {
        assertEquals(500, RetryRule.waitBeforeNextCall("GET", true, 429, 3, 0));
    }

    @Test
    void stopsAfterTooManyCalls() {
        assertEquals(RetryRule.STOP, RetryRule.waitBeforeNextCall("GET", true, 503, 5, 0));
    }

    @Test
    void stopsOnBadRequest() {
        assertEquals(RetryRule.STOP, RetryRule.waitBeforeNextCall("POST", true, 400, 1, 0));
    }

    @Test
    void doesNotRepeatPaymentWithoutKey() {
        assertEquals(RetryRule.STOP, RetryRule.waitBeforeNextCall("POST", false, 0, 1, 0));
    }

    @Test
    void obeysRetryAfter() {
        assertEquals(5000, RetryRule.waitBeforeNextCall("GET", true, 429, 1, 5));
    }

    @Test
    void stopsWhenRetryAfterIsTooLong() {
        assertEquals(RetryRule.STOP, RetryRule.waitBeforeNextCall("GET", true, 429, 1, 60));
    }
}
