package billing.legacy;

import billing.Bill;
import billing.BillingService;
import billing.Order;
import java.math.BigDecimal;
import java.math.RoundingMode;

/** Lets the old class answer the same question as a rewrite. It changes no amount. */
public class LegacyBilling implements BillingService {

    private final InvoiceManagerBean bean;

    public LegacyBilling(boolean caseRebate) {
        bean = caseRebate ? InvoiceManagerBean.withCaseRebate() : InvoiceManagerBean.getInstance();
    }

    @Override
    public Bill bill(Order order) {
        var invoice = bean.createInvoice(order.state(), order.unitPrice().doubleValue(), order.quantity());
        return new Bill(cents(invoice.getGoods()), cents(invoice.getDiscount()), cents(invoice.getShipping()),
                cents(invoice.getTax()), cents(invoice.getTotal()));
    }

    private static BigDecimal cents(double amount) {
        return BigDecimal.valueOf(amount).setScale(2, RoundingMode.HALF_UP);
    }
}
