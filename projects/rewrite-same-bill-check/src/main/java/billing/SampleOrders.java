package billing;

import java.math.BigDecimal;
import java.util.List;
import java.util.Random;
import java.util.stream.IntStream;

/** Made-up orders from a fixed seed, so every visitor and every test sees the same ones. */
public final class SampleOrders {

    public static final List<String> STATES = List.of("CA", "NY", "TX", "WA", "PA", "OR");

    private SampleOrders() {}

    public static List<Order> make() {
        Random random = new Random(2005);
        return IntStream.rangeClosed(1, 500).mapToObj(number -> {
            String state = STATES.get(random.nextInt(STATES.size()));
            BigDecimal price = BigDecimal.valueOf(50 + random.nextInt(3951), 2);
            // most orders are small, some are large
            double skew = random.nextDouble();
            int quantity = 1 + (int) (skew * skew * 72);
            return new Order(number, state, price, quantity);
        }).toList();
    }
}
