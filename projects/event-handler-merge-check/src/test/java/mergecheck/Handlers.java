package mergecheck;

import java.io.IOException;
import java.nio.charset.StandardCharsets;

/** Small handlers whose right and wrong ends can be worked out by hand. */
final class Handlers {
    static final String COUNTER = "CREATE TABLE counter (id VARCHAR(10) PRIMARY KEY, v INT NOT NULL);\nINSERT INTO counter VALUES ('c', 0), ('d', 0);";
    static final String TWO = "{\"id\":\"E-1\",\"n\":1}\n{\"id\":\"E-2\",\"n\":1}";
    static final String ONE = "{\"id\":\"E-1\",\"n\":1}";

    private Handlers() {
    }

    static Bench.Input sample() {
        return new Bench.Input(file("StockListener.java"), file("schema.sql"), file("events.jsonl"));
    }

    private static String file(String name) {
        try (var in = Handlers.class.getResourceAsStream("/sample/" + name)) {
            return new String(in.readAllBytes(), StandardCharsets.UTF_8);
        } catch (IOException e) {
            throw new IllegalStateException(e);
        }
    }

    /** A listener class around the given members; the listener itself is among them. */
    static String listener(String members) {
        return """
            @Component
            class Handler {
                record E(String id, int n) {}
                private final JdbcTemplate jdbc;
                private final KafkaTemplate<String, String> kafka;
            """ + members.indent(4) + "}\n";
    }

    static Bench.Report check(String members, String schema, String events) {
        return new Bench(new Bench.Input(listener(members), schema, events)).report();
    }

    static Bench.Row row(Bench.Report r, String id) {
        return r.rows().stream().filter(x -> x.id().equals(id)).findFirst().orElseThrow();
    }
}
