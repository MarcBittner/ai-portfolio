package dev.changereview;

import com.fasterxml.jackson.databind.JsonNode;
import java.util.List;
import java.util.Map;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
public class Api {
    private final Changes changes;

    Api(Changes changes) {
        this.changes = changes;
    }

    @GetMapping("/health")
    Map<String, String> health() {
        return Map.of("status", "ok");
    }

    @GetMapping("/api/changes")
    List<Review> queue() {
        return changes.all().stream().map(Review::of).toList();
    }

    @GetMapping("/api/changes/{id}")
    Review change(@PathVariable String id, @RequestParam(defaultValue = "false") boolean fixed) {
        Change c = changes.find(id).orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND));
        return Review.of(fixed ? Review.withFixes(c) : c);
    }

    @PostMapping("/api/review")
    Review review(@RequestBody JsonNode plan, @RequestParam(defaultValue = "prod-us") String account,
            @RequestParam(defaultValue = "us-east-1") String region, @RequestParam(defaultValue = "1") int tier) {
        return Review.of(new Change("pasted", "Your plan", "you", clip(account), clip(region), tier,
                Plan.resources(plan)));
    }

    @GetMapping("/api/standards")
    List<Map<String, Object>> standards() {
        List<Review> reviews = queue();
        return Standards.ALL.stream().map(s -> Map.<String, Object>of(
                "id", s.id(), "area", s.area(), "severity", s.severity().name(), "title", s.title(),
                "postMortem", s.postMortem(), "fix", s.fixText(),
                "openChanges", reviews.stream()
                        .filter(r -> r.findings().stream().anyMatch(f -> f.standard().equals(s.id())))
                        .map(Review::id).toList())).toList();
    }

    private static String clip(String value) {
        return value.replaceAll("[^a-zA-Z0-9-]", "").substring(0,
                Math.min(30, value.replaceAll("[^a-zA-Z0-9-]", "").length()));
    }

    @ExceptionHandler(IllegalArgumentException.class)
    ResponseEntity<Map<String, String>> badPlan(IllegalArgumentException e) {
        return ResponseEntity.badRequest().body(Map.of("error", e.getMessage()));
    }

    @ExceptionHandler(HttpMessageNotReadableException.class)
    ResponseEntity<Map<String, String>> notJson() {
        return ResponseEntity.badRequest().body(Map.of("error", "That is not valid JSON."));
    }
}
