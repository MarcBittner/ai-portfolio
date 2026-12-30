package burst;

import java.time.Duration;
import java.util.Map;
import java.util.concurrent.atomic.AtomicInteger;
import org.springframework.data.redis.core.ReactiveStringRedisTemplate;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ServerWebInputException;
import reactor.core.publisher.Mono;

@RestController
public class Api {
    private static final Duration LIVE_TTL = Duration.ofMinutes(10);
    private static final int RUNS_AT_ONCE = 2;

    private final Intake intake;
    private final BurstRun runs;
    private final ReactiveStringRedisTemplate redis;
    private final AtomicInteger running = new AtomicInteger();

    public Api(Intake intake, BurstRun runs, ReactiveStringRedisTemplate redis) {
        this.intake = intake;
        this.runs = runs;
        this.redis = redis;
    }

    @GetMapping("/health")
    Mono<Map<String, String>> health() {
        return redis.hasKey("health").map(x -> Map.of("status", "ok"));
    }

    @PostMapping("/api/orders")
    Mono<ResponseEntity<Map<String, Object>>> order(
            @RequestHeader(value = "Idempotency-Key", required = false) String key, @RequestBody Order order) {
        if (key == null || !key.matches("[A-Za-z0-9._-]{1,80}"))
            throw new InvalidInput("Idempotency-Key", "send an Idempotency-Key header: 1 to 80 letters, digits, dot, dash or underscore");
        if (order.orderId() == null || !order.orderId().matches("[A-Za-z0-9._-]{1,80}"))
            throw new InvalidInput("orderId", "orderId must be 1 to 80 letters, digits, dot, dash or underscore");
        if (order.cents() < 1 || order.cents() > 100_000_000L)
            throw new InvalidInput("cents", "cents must be between 1 and 100000000");
        return intake.accept("live", key, order, LIVE_TTL).map(outcome -> switch (outcome) {
            case ACCEPTED -> reply(HttpStatus.ACCEPTED, "queued", "New order. Queued once for the long-term store.", order);
            case REPEAT -> reply(HttpStatus.OK, "repeat", "Seen before. Nothing new was queued.", order);
            case CONFLICT -> reply(HttpStatus.UNPROCESSABLE_ENTITY, "conflict",
                    "This key already belongs to a different order. Nothing was queued.", order);
        });
    }

    private static ResponseEntity<Map<String, Object>> reply(HttpStatus status, String result, String message, Order order) {
        return ResponseEntity.status(status).body(Map.of("result", result, "message", message, "orderId", order.orderId()));
    }

    @PostMapping("/api/runs")
    Mono<BurstRun.Result> run(@RequestBody BurstRun.Settings settings) {
        BurstRun.Settings checked = settings.checked();
        return Mono.defer(() -> {
            if (running.incrementAndGet() > RUNS_AT_ONCE) {
                running.decrementAndGet();
                return Mono.error(new Busy());
            }
            return runs.run(checked).timeout(Duration.ofSeconds(60)).doFinally(s -> running.decrementAndGet());
        });
    }

    @PostMapping("/api/size")
    Sizing.Plan size(@RequestBody Sizing.Input input) {
        return Sizing.plan(input);
    }

    static class Busy extends RuntimeException {}

    @ExceptionHandler(InvalidInput.class)
    ResponseEntity<Map<String, String>> invalid(InvalidInput e) {
        return ResponseEntity.badRequest().body(Map.of("field", e.field, "error", e.getMessage()));
    }

    @ExceptionHandler(ServerWebInputException.class)
    ResponseEntity<Map<String, String>> unreadable(ServerWebInputException e) {
        return ResponseEntity.badRequest().body(Map.of("field", "body", "error", "the request body must be JSON with whole numbers"));
    }

    @ExceptionHandler(Busy.class)
    ResponseEntity<Map<String, String>> busy() {
        return ResponseEntity.status(HttpStatus.TOO_MANY_REQUESTS)
                .body(Map.of("field", "body", "error", "two runs are already going: try again in a few seconds"));
    }
}
