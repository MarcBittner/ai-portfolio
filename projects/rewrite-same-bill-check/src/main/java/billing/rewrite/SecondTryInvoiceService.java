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
 *
 * <p><b>To be confirmed:</b> the extra discount of 2.00 for every full 24 units is NOT in the
 * InvoiceManagerBean source. It is inferred from the old system's bills: it accounts for the
 * discount gap in the 20 differences listed (quantities 24 to 69), out of 202. Find where the old
 * system applies it (other code, or a different deployed version of the class), and rerun the
 * 500-order comparison. Quantities outside that range and the other 182 differences are unchecked.
 */
@Service
public class SecondTryInvoiceService implements BillingService {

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

    /** Inferred from the old system's bills, see the class comment. */
    private static final int UNITS_PER_BONUS = 24;
    private static final double BONUS_DISCOUNT = 2.00;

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
        double percentage = 0.0;
        if (quantity >= LARGE_ORDER_QUANTITY) {
            percentage = truncateToCents(goods * LARGE_ORDER_DISCOUNT);
        } else if (quantity >= MEDIUM_ORDER_QUANTITY) {
            percentage = truncateToCents(goods * MEDIUM_ORDER_DISCOUNT);
        }
        return percentage + (quantity / UNITS_PER_BONUS) * BONUS_DISCOUNT;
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

    /** Converts an amount in whole cents (give or take binary error) to a two-decimal BigDecimal. */
    private static BigDecimal money(double amount) {
        return BigDecimal.valueOf(amount).setScale(2, RoundingMode.HALF_UP);
    }
}
