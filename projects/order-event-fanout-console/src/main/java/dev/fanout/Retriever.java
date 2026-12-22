package dev.fanout;

import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import org.springframework.core.io.Resource;
import org.springframework.core.io.support.PathMatchingResourcePatternResolver;

/** BM25 over the runbooks. A production build would query OpenSearch here. */
public class Retriever {
    public record Doc(String id, String title, String text) {}

    private final List<Doc> docs = new ArrayList<>();

    public Retriever() {
        try {
            for (Resource r : new PathMatchingResourcePatternResolver().getResources("classpath:/runbooks/*.md")) {
                String body = r.getContentAsString(StandardCharsets.UTF_8).strip();
                int cut = body.indexOf('\n');
                docs.add(new Doc(r.getFilename().replace(".md", ""), body.substring(2, cut), body.substring(cut + 1)));
            }
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
        docs.sort(Comparator.comparing(Doc::id));
    }

    public List<Doc> search(String query, int k) {
        double average = docs.stream().mapToInt(d -> terms(d).size()).average().orElse(1);
        Set<String> wanted = new HashSet<>(tokens(query));
        record Hit(Doc doc, double score) {}
        return docs.stream().map(d -> {
            List<String> terms = terms(d);
            double score = 0;
            for (String w : wanted) {
                long tf = terms.stream().filter(w::equals).count();
                long df = docs.stream().filter(o -> terms(o).contains(w)).count();
                double idf = Math.log(1 + (docs.size() - df + 0.5) / (df + 0.5));
                score += idf * tf * 2.2 / (tf + 1.2 * (0.25 + 0.75 * terms.size() / average));
            }
            return new Hit(d, score);
        }).filter(h -> h.score() > 0).sorted(Comparator.comparingDouble(Hit::score).reversed())
                .limit(k).map(Hit::doc).toList();
    }

    private static List<String> terms(Doc d) {
        return tokens(d.title() + " " + d.text());
    }

    static List<String> tokens(String s) {
        return Arrays.stream(s.toLowerCase().split("[^a-z0-9]+"))
                .filter(t -> t.length() > 2 && !Set.of("the", "and", "was", "did", "this", "why", "order", "what", "not",
                        "for", "are", "its", "has", "how").contains(t))
                .toList();
    }
}
