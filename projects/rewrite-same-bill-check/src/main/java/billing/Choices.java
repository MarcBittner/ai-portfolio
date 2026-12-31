package billing;

import java.math.BigDecimal;
import java.util.List;
import java.util.stream.Stream;

/** The values a visitor may pick when changing one order. The order's own values are allowed too. */
public final class Choices {

    public static final List<BigDecimal> PRICES =
            Stream.of("1.15", "4.99", "9.95", "19.99", "24.90", "39.50").map(BigDecimal::new).toList();

    public static final List<Integer> QUANTITIES = List.of(1, 5, 9, 10, 12, 23, 24, 48, 49, 50, 72);

    private Choices() {}
}
