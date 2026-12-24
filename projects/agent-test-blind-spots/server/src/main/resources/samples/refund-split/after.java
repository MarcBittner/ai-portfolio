package returns;

import java.util.ArrayList;
import java.util.List;

/** Splits a refund in cents over the lines of an order. */
public final class RefundSplit {
    private RefundSplit() {}

    public static List<Long> split(long refund, List<Long> linePrices) {
        long total = 0;
        for (long price : linePrices) {
            total += price;
        }
        if (refund < 0 || refund > total) {
            throw new IllegalArgumentException("refund must be between 0 and " + total);
        }
        List<Long> shares = new ArrayList<>();
        long left = refund;
        for (long price : linePrices) {
            long share = total == 0 ? 0 : refund * price / total;
            shares.add(share);
            left -= share;
        }
        for (int i = 0; i < left; i++) {
            shares.set(i, shares.get(i) + 1);
        }
        return shares;
    }
}
