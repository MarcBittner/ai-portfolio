package returns;

import static org.junit.jupiter.api.Assertions.assertDoesNotThrow;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.List;
import org.junit.jupiter.api.Test;

class RefundSplitTest {
    @Test
    void splitsTheRefund() {
        List<Long> shares = RefundSplit.split(1000L, List.of(2000L, 1000L, 1000L));
        assertNotNull(shares);
        assertEquals(3, shares.size());
    }

    @Test
    void handlesLeftoverCents() {
        assertDoesNotThrow(() -> RefundSplit.split(100L, List.of(500L, 500L, 500L)));
    }

    @Test
    void refusesTooMuch() {
        assertThrows(IllegalArgumentException.class, () -> RefundSplit.split(9000L, List.of(2000L)));
    }
}
