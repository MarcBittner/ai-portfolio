package invoices;

import java.math.BigDecimal;
import java.math.RoundingMode;

/** VAT for one invoice line. */
public final class LineVat {
    private LineVat() {}

    public static BigDecimal vat(BigDecimal unitPrice, int quantity, BigDecimal rate) {
        if (quantity < 1) {
            throw new IllegalArgumentException("quantity must be 1 or more");
        }
        BigDecimal net = unitPrice.multiply(BigDecimal.valueOf(quantity));
        if (quantity >= 10) {
            net = net.multiply(new BigDecimal("0.95"));
        }
        return net.multiply(rate).setScale(2, RoundingMode.HALF_UP);
    }
}
