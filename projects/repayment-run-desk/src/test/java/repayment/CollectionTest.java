package repayment;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static repayment.Collection.Action.DEBIT;
import static repayment.Collection.Action.STOP_TOO_MANY_RETURNS;
import static repayment.Collection.Action.WAIT_LOW_BALANCE;

import org.junit.jupiter.api.Test;

class CollectionTest {
    @Test
    void debitsOnlyWhenTheCushionIsLeft() {
        assertEquals(DEBIT, Collection.decide(9500, 7500, 0));
        assertEquals(WAIT_LOW_BALANCE, Collection.decide(9499, 7500, 0));
    }

    @Test
    void stopsAfterTwoReturnsWhateverTheBalance() {
        assertEquals(DEBIT, Collection.decide(100000, 7500, 1));
        assertEquals(STOP_TOO_MANY_RETURNS, Collection.decide(100000, 7500, 2));
    }
}
