package ledger;

import java.util.Map;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;

@RestController
@RequestMapping("/api")
public class Api {
    public record FundReq(String employer, long amountMinor) {}

    public record CreateReq(String employer, String member, long amountMinor, String description) {}

    public record ReconReq(String day, String scenario) {}

    private final Engine engine;
    private final ObjectMapper om;

    public Api(Engine engine, ObjectMapper om) {
        this.engine = engine;
        this.om = om;
    }

    private ResponseEntity<String> reply(Engine.Out o) {
        ResponseEntity.BodyBuilder b = ResponseEntity.status(o.status()).contentType(MediaType.APPLICATION_JSON);
        if (o.replay()) b.header("Idempotent-Replay", "true");
        return b.body(o.json());
    }

    private ResponseEntity<String> plain(Object o) {
        try {
            return ResponseEntity.ok().contentType(MediaType.APPLICATION_JSON).body(om.writeValueAsString(o));
        } catch (JsonProcessingException e) {
            throw new IllegalStateException(e);
        }
    }

    @GetMapping("/state")
    public ResponseEntity<String> state() {
        return plain(engine.state());
    }

    @PostMapping("/fund")
    public ResponseEntity<String> fund(@RequestHeader(value = "Idempotency-Key", required = false) String key, @RequestBody FundReq r) {
        return reply(engine.idempotent(key, "fund|" + r.employer() + "|" + r.amountMinor(), () -> engine.fund(r.employer(), r.amountMinor())));
    }

    @PostMapping("/reimbursements")
    public ResponseEntity<String> create(@RequestHeader(value = "Idempotency-Key", required = false) String key, @RequestBody CreateReq r) {
        return reply(engine.idempotent(key, "create|" + r.employer() + "|" + r.member() + "|" + r.amountMinor() + "|" + r.description(),
                () -> engine.create(r.employer(), r.member(), r.amountMinor(), r.description())));
    }

    @PostMapping("/reimbursements/{id}/{action}")
    public ResponseEntity<String> act(@RequestHeader(value = "Idempotency-Key", required = false) String key, @PathVariable String id, @PathVariable String action) {
        return reply(engine.idempotent(key, "tx|" + id + "|" + action, () -> engine.transition(id, action)));
    }

    @PostMapping("/txns/{id}/reverse")
    public ResponseEntity<String> reverse(@RequestHeader(value = "Idempotency-Key", required = false) String key, @PathVariable long id) {
        return reply(engine.idempotent(key, "reverse|" + id, () -> engine.reverseFunding(id)));
    }

    @PostMapping("/reconcile")
    public ResponseEntity<String> reconcile(@RequestBody ReconReq r) {
        return plain(engine.reconcile(r.day(), r.scenario()));
    }

    @PostMapping("/sandbox/tamper")
    public ResponseEntity<String> tamper() {
        return plain(engine.tamper());
    }

    @PostMapping("/sandbox/sample-day")
    public ResponseEntity<String> sample() {
        return plain(engine.sampleDay());
    }

    @PostMapping("/sandbox/reset")
    public ResponseEntity<String> reset() {
        engine.reset();
        return plain(Map.of("reset", true));
    }

    @GetMapping("/invariants")
    public ResponseEntity<String> invariants() {
        return plain(engine.invariants());
    }

    @ExceptionHandler(ApiError.class)
    public ResponseEntity<String> error(ApiError e) {
        try {
            return ResponseEntity.status(e.status).contentType(MediaType.APPLICATION_JSON).body(om.writeValueAsString(Map.of("error", e.code, "message", e.getMessage())));
        } catch (JsonProcessingException x) {
            return ResponseEntity.status(HttpStatus.INTERNAL_SERVER_ERROR).build();
        }
    }
}
