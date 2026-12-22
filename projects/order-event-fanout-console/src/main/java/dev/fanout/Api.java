package dev.fanout;

import java.util.Arrays;
import java.util.List;
import java.util.Map;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
public class Api {
    public record Publish(Pipeline.Scenario scenario) {}

    public record Question(String question) {}

    private final Pipeline pipeline;
    private final Assistant assistant;

    public Api(Pipeline pipeline, Assistant assistant) {
        this.pipeline = pipeline;
        this.assistant = assistant;
    }

    @GetMapping("/health")
    public Map<String, String> health() {
        return Map.of("status", "ok");
    }

    @GetMapping("/api/console")
    public Map<String, Object> console() {
        return Map.of(
                "orders", pipeline.orders(),
                "scenarios", Arrays.stream(Pipeline.Scenario.values())
                        .map(s -> Map.of("id", s.name(), "label", s.label, "fix", s.fix)).toList(),
                "queues", Pipeline.QUEUES,
                "states", pipeline.machine().states(),
                "definition", pipeline.machine().describe().get("definition"));
    }

    @PostMapping("/api/orders")
    public Pipeline.Order publish(@RequestBody Publish request) {
        if (request.scenario() == null) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "scenario is required");
        }
        return pipeline.publish(request.scenario());
    }

    @PostMapping("/api/orders/{id}/redrive")
    public Pipeline.Order redrive(@PathVariable String id) {
        Pipeline.Order order = pipeline.redrive(id);
        if (order == null) {
            throw new ResponseStatusException(HttpStatus.CONFLICT, "nothing to redrive for this order");
        }
        return order;
    }

    @PostMapping("/api/orders/{id}/ask")
    public Assistant.Answer ask(@PathVariable String id, @RequestBody Question request) {
        Pipeline.Order order = pipeline.order(id);
        String question = request.question() == null ? "" : request.question().strip();
        if (order == null) {
            throw new ResponseStatusException(HttpStatus.NOT_FOUND, "unknown order");
        }
        if (question.isEmpty() || question.length() > 300) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "question must be 1 to 300 characters");
        }
        return assistant.ask(order, question);
    }

    @PostMapping("/api/reset")
    public List<Pipeline.Order> reset() {
        pipeline.reset();
        return pipeline.orders();
    }
}
