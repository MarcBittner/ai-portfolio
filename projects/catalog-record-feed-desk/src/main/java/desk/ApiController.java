package desk;

import java.util.List;
import java.util.Map;
import java.util.Set;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import tools.jackson.core.JacksonException;

@RestController
public class ApiController {
    record Rules(List<String> rules) {
        Set<String> chosen() {
            return rules == null ? Set.of() : Set.copyOf(rules);
        }
    }

    private final FeedService feed;

    ApiController(FeedService feed) {
        this.feed = feed;
    }

    @GetMapping("/health")
    Map<String, Object> health() {
        return Map.of("status", "ok", "searchable", feed.status().get("searchable"));
    }

    @GetMapping("/api/v1/status")
    Map<String, Object> status() {
        return feed.status();
    }

    @GetMapping("/api/v1/records")
    List<Map<String, Object>> records(@RequestParam(defaultValue = "") String q) {
        return feed.search(q.length() > 100 ? q.substring(0, 100) : q);
    }

    /** The cataloging system's entry point. A message that breaks the contract is parked, never dropped. */
    @PostMapping("/api/v1/record-events")
    ResponseEntity<Map<String, Object>> receive(@RequestBody String payload) {
        if (payload.length() > 4000) {
            return ResponseEntity.status(413).body(Map.of("error", "Message is over 4000 characters."));
        }
        var result = feed.ingest(payload);
        return ResponseEntity.status("parked".equals(result.get("status")) ? 422 : 200).body(result);
    }

    @GetMapping("/api/v1/parked")
    List<Map<String, Object>> parked() {
        return feed.parkedByCause();
    }

    @PostMapping("/api/v1/replay/preview")
    FeedService.Result preview(@RequestBody Rules rules) {
        return feed.replay(rules.chosen(), false);
    }

    @PostMapping("/api/v1/replay")
    FeedService.Result replay(@RequestBody Rules rules) {
        return feed.replay(rules.chosen(), true);
    }

    @GetMapping("/api/v1/contract-checks")
    List<Map<String, Object>> checks() {
        return feed.checks();
    }

    @PostMapping("/api/v1/contract-checks/{recordId}")
    List<Map<String, Object>> saveCheck(@PathVariable String recordId) {
        feed.saveCheck(recordId);
        return feed.checks();
    }

    @GetMapping("/api/v1/incident-review")
    Map<String, Object> review() {
        return feed.review();
    }

    @PostMapping("/api/v1/reset")
    Map<String, Object> reset() {
        feed.reset();
        return feed.status();
    }

    @ExceptionHandler(JacksonException.class)
    ResponseEntity<Map<String, String>> notJson() {
        return ResponseEntity.badRequest().body(Map.of("error", "Message is not valid JSON."));
    }

    @ExceptionHandler({IllegalArgumentException.class, IllegalStateException.class})
    ResponseEntity<Map<String, String>> refused(RuntimeException e) {
        return ResponseEntity.status(HttpStatus.CONFLICT).body(Map.of("error", e.getMessage()));
    }
}
