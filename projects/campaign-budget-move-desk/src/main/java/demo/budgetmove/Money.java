package demo.budgetmove;

import java.math.BigDecimal;
import java.util.Locale;

final class Money {
    static final long MAX = 100_000_000_00L;

    private Money() {}

    static long parse(String text, String name, boolean negativeAllowed) {
        String t = text == null ? "" : text.replaceAll("[\\s\\u00a0\\u202f]", "").replaceFirst("(?i)(zł|pln)$", "");
        // 1,500 is a thousand and a half; 1500,50 is the Polish way to write 1500.50.
        if (t.matches("-?\\d+(,\\d{3})+(\\.\\d*)?")) t = t.replace(",", "");
        else if (t.matches("-?\\d+,\\d{1,2}")) t = t.replace(',', '.');
        if (!t.matches("-?\\d{1,9}(\\.\\d{1,2})?")) {
            throw new Refused(name + " needs an amount in zł, for example 1500 or 1500.50.");
        }
        long v = new BigDecimal(t).movePointRight(2).longValueExact();
        if (v == 0 || v < 0 && !negativeAllowed || Math.abs(v) > MAX) {
            throw new Refused(name + " has to be more than 0 and at most 100,000,000 zł.");
        }
        return v;
    }

    static String show(long grosze) {
        return String.format(Locale.US, "%s%,d.%02d zł", grosze < 0 ? "-" : "", Math.abs(grosze) / 100, Math.abs(grosze) % 100);
    }
}
