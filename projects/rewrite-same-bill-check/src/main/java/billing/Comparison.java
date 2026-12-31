package billing;

import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.List;

public final class Comparison {

    public record Difference(Order order, Bill oldBill, Bill newBill, String field) {}

    public record Result(int same, List<Difference> different) {}

    private Comparison() {}

    /** The first line of the bill that is not the same to the cent, or null. */
    public static String firstDifference(Bill a, Bill b) {
        if (differs(a.goods(), b.goods())) return "goods";
        if (differs(a.discount(), b.discount())) return "discount";
        if (differs(a.shipping(), b.shipping())) return "shipping";
        if (differs(a.tax(), b.tax())) return "tax";
        if (differs(a.total(), b.total())) return "total";
        return null;
    }

    private static boolean differs(BigDecimal a, BigDecimal b) {
        return a.compareTo(b) != 0;
    }

    public static Result run(List<Order> orders, BillingService oldCode, BillingService newCode) {
        List<Difference> different = new ArrayList<>();
        for (Order order : orders) {
            Bill a = oldCode.bill(order);
            Bill b = newCode.bill(order);
            String field = firstDifference(a, b);
            if (field != null) {
                different.add(new Difference(order, a, b, field));
            }
        }
        return new Result(orders.size() - different.size(), different);
    }
}
