package blindspots.server;

import java.io.IOException;
import java.io.InputStream;
import java.io.UncheckedIOException;
import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.stream.Stream;
import org.springframework.stereotype.Component;

@Component
class Samples {
    record Sample(String id, String title, String ticket, String before, String after, String tests) {}

    private final List<Sample> all = Stream.of(
        load("payment-retry", "Payment retry"), load("refund-split", "Refund split"), load("invoice-vat", "Invoice VAT")).toList();

    List<Sample> all() {
        return all;
    }

    private static Sample load(String id, String title) {
        return new Sample(id, title, read(id, "ticket.txt"), read(id, "before.java"), read(id, "after.java"), read(id, "tests.java"));
    }

    private static String read(String id, String file) {
        try (InputStream in = Samples.class.getResourceAsStream("/samples/" + id + "/" + file)) {
            return new String(in.readAllBytes(), StandardCharsets.UTF_8);
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
    }
}
