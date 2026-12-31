package billing;

import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.charset.StandardCharsets;
import java.util.List;
import org.springframework.core.io.ClassPathResource;
import org.springframework.stereotype.Component;

/** The line of the old class and of a rewrite that work out the discount, read from their sources. */
@Component
public class CauseLines {

    public record Line(String file, int number, String text) {}

    public record Pair(Line old, @com.fasterxml.jackson.annotation.JsonProperty("new") Line rewrite) {}

    private final Line rule = find("legacy/InvoiceManagerBean.java", "(qty / 24)");
    private final Line first = find("rewrite/FirstTryInvoiceService.java", "double discount = discount(");
    private final Line second = find("rewrite/SecondTryInvoiceService.java", "return percentage + (quantity / UNITS_PER_BONUS)");

    public Pair forRewrite(String rewrite) {
        return new Pair(rule, rewrite.equals("first") ? first : second);
    }

    private static Line find(String path, String marker) {
        List<String> lines = read("source/" + path).lines().toList();
        List<Integer> found = java.util.stream.IntStream.range(0, lines.size())
                .filter(i -> lines.get(i).contains(marker)).boxed().toList();
        if (found.size() != 1) {
            throw new IllegalStateException(marker + " found " + found.size() + " times in " + path);
        }
        String file = path.substring(path.indexOf('/') + 1);
        return new Line(file, found.get(0) + 1, lines.get(found.get(0)).strip());
    }

    private static String read(String resource) {
        try {
            return new ClassPathResource(resource).getContentAsString(StandardCharsets.UTF_8);
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
    }
}
