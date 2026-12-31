package billing.legacy;

import java.io.Serializable;
import java.util.Hashtable;

/**
 * InvoiceManagerBean - builds the invoice for one order line.
 * Looked up as a singleton by the order servlets.
 */
public class InvoiceManagerBean implements Serializable {

    private static final long serialVersionUID = 1L;
    private static InvoiceManagerBean instance = null;
    private static final Hashtable TAX_RATES = new Hashtable();

    static {
        TAX_RATES.put("CA", Double.valueOf(0.0725));
        TAX_RATES.put("NY", Double.valueOf(0.04));
        TAX_RATES.put("TX", Double.valueOf(0.0625));
        TAX_RATES.put("WA", Double.valueOf(0.065));
        TAX_RATES.put("PA", Double.valueOf(0.06));
        TAX_RATES.put("OR", Double.valueOf(0.0));
    }

    // RULE-START
    private boolean caseRebate = false;

    public static InvoiceManagerBean withCaseRebate() {
        InvoiceManagerBean bean = new InvoiceManagerBean();
        bean.caseRebate = true;
        return bean;
    }

    // RULE-END
    public static synchronized InvoiceManagerBean getInstance() {
        if (instance == null) {
            instance = new InvoiceManagerBean();
        }
        return instance;
    }

    public InvoiceVO createInvoice(String stateCode, double unitPrice, int qty) {
        Double rate = (Double) TAX_RATES.get(stateCode);
        if (rate == null) {
            throw new IllegalArgumentException("Unknown state: " + stateCode);
        }

        double goods = unitPrice * qty;

        double discount = 0.0;
        if (qty >= 50) {
            discount = truncate(goods * 0.10);
        } else if (qty >= 10) {
            discount = truncate(goods * 0.05);
        }

        // RULE-START
        if (caseRebate) {
            discount = discount + (qty / 24) * 2.00; // 2.00 off for every full case of 24
        }

        // RULE-END
        // small orders pay shipping, plus a handling charge for every full dozen
        double shipping = 0.0;
        if (goods < 100.0) {
            shipping = 7.95 + (qty / 12) * 1.50;
        }

        double taxable = goods - discount;
        if (!"CA".equals(stateCode)) {
            taxable = taxable + shipping;
        }
        double tax = round(taxable * rate.doubleValue());

        double total = round(goods - discount + shipping + tax);

        InvoiceVO vo = new InvoiceVO();
        vo.setGoods(round(goods));
        vo.setDiscount(discount);
        vo.setShipping(round(shipping));
        vo.setTax(tax);
        vo.setTotal(total);
        return vo;
    }

    private static double round(double amount) {
        return Math.floor(amount * 100.0 + 0.5) / 100.0;
    }

    private static double truncate(double amount) {
        return Math.floor(amount * 100.0) / 100.0;
    }

    public static class InvoiceVO implements Serializable {
        private static final long serialVersionUID = 1L;
        private double goods;
        private double discount;
        private double shipping;
        private double tax;
        private double total;

        public double getGoods() { return goods; }
        public void setGoods(double goods) { this.goods = goods; }
        public double getDiscount() { return discount; }
        public void setDiscount(double discount) { this.discount = discount; }
        public double getShipping() { return shipping; }
        public void setShipping(double shipping) { this.shipping = shipping; }
        public double getTax() { return tax; }
        public void setTax(double tax) { this.tax = tax; }
        public double getTotal() { return total; }
        public void setTotal(double total) { this.total = total; }
    }
}
