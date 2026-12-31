package billing.rewrite;

import billing.Bill;
import billing.BillingService;
import billing.Order;
import org.springframework.stereotype.Service;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Map;

/**
 * Replacement for the legacy InvoiceManagerBean.
 *
 * <p>Money enters and leaves as {@link BigDecimal}, but the arithmetic is deliberately done in
 * {@code double}, in the same order as the legacy class. Its binary floating-point results can
 * differ by a cent from exact decimal arithmetic, and customers must get the same bill as before.
 * Changing this to BigDecimal arithmetic is a change in billing behaviour, not just a refactoring.
 */
@Service
public class FirstTryInvoiceService implements BillingService {

    private static final Map<String, Double> TAX_RATES = Map.of(
            "CA", 0.0725,
            "NY", 0.04,
            "TX", 0.0625,
            "WA", 0.065,
            "PA", 0.06,
            "OR", 0.0);

    private static final int LARGE_ORDER_QUANTITY = 50;
    private static final int MEDIUM_ORDER_QUANTITY = 10;
    private static final double LARGE_ORDER_DISCOUNT = 0.10;
    private static final double MEDIUM_ORDER_DISCOUNT = 0.05;

    private static final double FREE_SHIPPING_THRESHOLD = 100.0;
    private static final double BASE_SHIPPING = 7.95;
    private static final double HANDLING_PER_DOZEN = 1.50;

    /** California does not tax shipping. */
    private static final String SHIPPING_UNTAXED_STATE = "CA";

    @Override
    public Bill bill(Order order) {
        var rate = TAX_RATES.get(order.state());
        if (rate == null) {
            throw new IllegalArgumentException("Unknown state: " + order.state());
        }

        int quantity = order.quantity();
        double goods = order.unitPrice().doubleValue() * quantity;
        double discount = discount(goods, quantity);
        double shipping = shipping(goods, quantity);

        double taxable = goods - discount;
        if (!SHIPPING_UNTAXED_STATE.equals(order.state())) {
            taxable += shipping;
        }
        double tax = roundToCents(taxable * rate);
        double total = roundToCents(goods - discount + shipping + tax);

        return new Bill(
                money(roundToCents(goods)),
                money(discount),
                money(roundToCents(shipping)),
                money(tax),
                money(total));
    }

    private static double discount(double goods, int quantity) {
        if (quantity >= LARGE_ORDER_QUANTITY) {
            return truncateToCents(goods * LARGE_ORDER_DISCOUNT);
        }
        if (quantity >= MEDIUM_ORDER_QUANTITY) {
            return truncateToCents(goods * MEDIUM_ORDER_DISCOUNT);
        }
        return 0.0;
    }

    /** Small orders pay shipping, plus a handling charge for every full dozen. */
    private static double shipping(double goods, int quantity) {
        if (goods >= FREE_SHIPPING_THRESHOLD) {
            return 0.0;
        }
        return BASE_SHIPPING + (quantity / 12) * HANDLING_PER_DOZEN;
    }

    private static double roundToCents(double amount) {
        return Math.floor(amount * 100.0 + 0.5) / 100.0;
    }

    private static double truncateToCents(double amount) {
        return Math.floor(amount * 100.0) / 100.0;
    }

    /** Converts an amount already reduced to whole cents into a two-decimal BigDecimal. */
    private static BigDecimal money(double amount) {
        return BigDecimal.valueOf(amount).setScale(2, RoundingMode.HALF_UP);
    }
}
