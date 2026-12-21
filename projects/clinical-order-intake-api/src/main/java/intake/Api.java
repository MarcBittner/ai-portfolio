package intake;

import java.time.LocalDate;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
public class Api {
    private final OrderService orders;
    private final Audit audit;
    private final Intake intake;

    public Api(OrderService orders, Audit audit, Intake intake) {
        this.orders = orders;
        this.audit = audit;
        this.intake = intake;
    }

    @GetMapping("/health")
    public Map<String, String> health() {
        return Map.of("status", "ok");
    }

    @PostMapping("/api/orders")
    public ResponseEntity<?> create(@RequestBody OrderRequest req, @RequestHeader(value = "Idempotency-Key", required = false) String key) {
        Object r = orders.create(req, key, LocalDate.now());
        if (r instanceof OrderService.Invalid inv) {
            return ResponseEntity.unprocessableEntity().body(Map.of("title", "order does not meet the contract", "errors", inv.errors()));
        }
        OrderService.Created c = (OrderService.Created) r;
        Map<String, Object> body = new LinkedHashMap<>(c.order());
        body.put("idempotentReplay", c.replay());
        return c.replay() ? ResponseEntity.ok(body) : ResponseEntity.status(201).body(body);
    }

    @GetMapping("/api/orders")
    public List<Map<String, Object>> list() {
        return orders.list();
    }

    @GetMapping("/api/orders/{id}")
    public ResponseEntity<?> one(@PathVariable String id) {
        Map<String, Object> o = orders.get(id);
        return o == null ? ResponseEntity.notFound().build() : ResponseEntity.ok(o);
    }

    public record LabEvent(String eventId, String orderId, int seq, String type) {}

    @PostMapping("/api/lab-events")
    public Map<String, Object> event(@RequestBody LabEvent e) {
        OrderService.EventResult r = orders.onEvent(e.eventId(), e.orderId(), e.seq(), e.type());
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("eventId", e.eventId());
        m.put("outcome", r.outcome());
        m.put("detail", r.detail());
        m.put("order", orders.get(e.orderId()));
        return m;
    }

    public record DraftReq(String text) {}

    @PostMapping("/api/intake/draft")
    public Map<String, Object> draft(@RequestBody DraftReq r, @RequestHeader(value = "x-visitor-id", defaultValue = "anon") String visitor) {
        return intake.draft(r.text() == null ? "" : r.text(), visitor);
    }

    @GetMapping("/api/audit")
    public Map<String, Object> audit() {
        return Map.of("verify", audit.verify(), "entries", audit.entries());
    }

    @GetMapping("/api/log")
    public Map<String, Object> log() {
        return Map.of("lines", audit.logTail(), "published", orders.published(), "held", orders.heldCount());
    }

    @GetMapping("/api/contract")
    public List<Map<String, String>> contract() {
        return List.of(
                Map.of("method", "POST", "path", "/api/orders", "rule", "422 with per-field errors; Idempotency-Key returns the first order on retry (200); response carries a patient token, never name or DOB"),
                Map.of("method", "GET", "path", "/api/orders/{id}", "rule", "status moves RECEIVED > SAMPLE_RECEIVED > ACCESSIONED > SEQUENCED > REPORTED"),
                Map.of("method", "POST", "path", "/api/lab-events", "rule", "at-least-once, out-of-order safe: duplicate absorbed, gap held, stale refused"),
                Map.of("method", "POST", "path", "/api/intake/draft", "rule", "free text to an order draft; the model sees masked text only; its answer is accepted only if the panel/sample pair is allowed"),
                Map.of("method", "GET", "path", "/api/audit", "rule", "hash chain over order and status changes; verify flag"),
                Map.of("method", "GET", "path", "/api/log", "rule", "application log after PHI masking, plus messages published to the status topic"));
    }
}
