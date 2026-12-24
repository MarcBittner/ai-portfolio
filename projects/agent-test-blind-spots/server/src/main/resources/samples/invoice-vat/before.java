package invoices;

import java.math.BigDecimal;
import java.math.RoundingMode;

/** VAT for one invoice line. */
public final class LineVat {
    private LineVat() {}

    public static BigDecimal vat(BigDecimal unitPrice, int quantity, BigDecimal rate) {
        BigDecimal net = unitPrice.multiply(BigDecimal.valueOf(quantity));
        return net.multiply(rate).setScale(2, RoundingMode.HALF_UP);
    }
}
