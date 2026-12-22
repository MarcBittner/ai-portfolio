package matcher;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import org.springframework.core.io.ClassPathResource;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

/** Stand-in for two outside review sites: paged, and each page fails once before it answers. */
@RestController
public class Providers {
    private final JsonNode feeds;
    private final Set<String> failed = ConcurrentHashMap.newKeySet();

    Providers(ObjectMapper json) throws IOException {
        feeds = json.readTree(new ClassPathResource("seed/providers.json").getInputStream());
    }

    void reset() {
        failed.clear();
    }

    @GetMapping("/provider/{source}/reviews")
    ResponseEntity<?> reviews(@PathVariable String source, @RequestParam(defaultValue = "0") int page) {
        JsonNode pages = feeds.get(source);
        if (pages == null || page < 0) return ResponseEntity.notFound().build();
        if (failed.add(source + ":" + page)) {
            return source.equals("map-listing")
                    ? ResponseEntity.status(429).header("Retry-After", "1").build()
                    : ResponseEntity.status(503).build();
        }
        var body = new java.util.LinkedHashMap<String, Object>();
        body.put("reviews", page < pages.size() ? pages.get(page) : java.util.List.of());
        body.put("nextPage", page + 1 < pages.size() ? page + 1 : null);
        return ResponseEntity.ok(body);
    }
}
