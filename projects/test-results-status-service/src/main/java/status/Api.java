package status;

import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
public class Api {
    private final StatusService svc;
    private final Requirements reqs;

    public Api(StatusService svc, Requirements reqs) {
        this.svc = svc;
        this.reqs = reqs;
    }

    public record LabEvent(String eventId, String caseId, int stage) {}

    @GetMapping("/health")
    public Map<String, String> health() {
        return Map.of("status", "ok");
    }

    @GetMapping("/api/v1/cases")
    public ResponseEntity<?> list(@RequestParam(defaultValue = "patient") String role) {
        if (!StatusService.ROLES.contains(role)) {
            return bad(role);
        }
        return ResponseEntity.ok(svc.list(role));
    }

    @GetMapping("/api/v1/cases/{id}")
    public ResponseEntity<?> one(@PathVariable String id, @RequestParam(defaultValue = "patient") String role) {
        if (!StatusService.ROLES.contains(role)) {
            return bad(role);
        }
        Map<String, Object> v = svc.view(id, role);
        return v == null ? ResponseEntity.notFound().build() : ResponseEntity.ok(v);
    }

    @GetMapping("/api/v1/cases/{id}/events")
    public List<Map<String, Object>> history(@PathVariable String id) {
        return svc.history(id);
    }

    @PostMapping("/api/v1/events")
    public ResponseEntity<?> event(@RequestBody LabEvent e) {
        StatusService.Outcome o = svc.apply(e.eventId(), e.caseId(), e.stage());
        Map<String, Object> body = new LinkedHashMap<>();
        body.put("outcome", o);
        body.put("eventId", e.eventId());
        return switch (o) {
            case APPLIED -> ResponseEntity.status(202).body(body);
            case DUPLICATE, STALE -> ResponseEntity.ok(body);
            case UNKNOWN_CASE -> ResponseEntity.status(404).body(body);
            case INVALID -> ResponseEntity.unprocessableEntity().body(body);
        };
    }

    @GetMapping("/api/v1/requirements")
    public List<Requirements.Req> requirements() {
        return Requirements.ALL;
    }

    @PostMapping("/api/v1/requirements/check")
    public List<Requirements.Check> check() {
        return reqs.run();
    }

    @PostMapping("/api/v1/burst")
    public Requirements.Burst burst(@RequestParam(defaultValue = "2000") int n) {
        return reqs.burst(Math.max(10, Math.min(n, 5000)), 8);
    }

    @GetMapping("/api/v1/access-log")
    public Map<String, Object> accessLog() {
        return svc.accessLog();
    }

    private static ResponseEntity<?> bad(String role) {
        return ResponseEntity.badRequest().body(Map.of("title", "unknown role", "role", role, "allowed", StatusService.ROLES));
    }
}
