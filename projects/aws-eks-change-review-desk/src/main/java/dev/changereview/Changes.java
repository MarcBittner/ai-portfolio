package dev.changereview;

import com.fasterxml.jackson.databind.JsonNode;
import java.io.IOException;
import java.io.InputStream;
import java.io.UncheckedIOException;
import java.util.ArrayList;
import java.util.List;
import java.util.Optional;
import org.springframework.stereotype.Component;

/** The invented change queue shipped with the demo. */
@Component
public class Changes {
    private final List<Change> all = new ArrayList<>();

    public Changes() {
        try (InputStream in = getClass().getResourceAsStream("/changes/queue.json")) {
            for (JsonNode c : Json.MAPPER.readTree(in)) {
                all.add(new Change(c.path("id").asText(), c.path("title").asText(), c.path("author").asText(),
                        c.path("account").asText(), c.path("region").asText(), c.path("tier").asInt(),
                        Plan.resources(c.path("plan"))));
            }
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
    }

    List<Change> all() {
        return all;
    }

    Optional<Change> find(String id) {
        return all.stream().filter(c -> c.id().equals(id)).findFirst();
    }
}
