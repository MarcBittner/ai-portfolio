package desk;

import java.util.Map;
import java.util.UUID;
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
public class Api {
    record Burst(String from, String to, long cents, int count) {}

    private final Ledger ledger;

    Api(Ledger ledger) {
        this.ledger = ledger;
    }

    @GetMapping("/health")
    Map<String, String> health() {
        return Map.of("status", "ok");
    }

    @PostMapping("/api/sandboxes")
    ResponseEntity<Map<String, UUID>> open() {
        return ResponseEntity.status(HttpStatus.CREATED).body(Map.of("sandbox", ledger.open()));
    }

    @GetMapping("/api/sandboxes/{s}")
    Map<String, Object> state(@PathVariable UUID s) {
        return ledger.state(s);
    }

    @PutMapping("/api/sandboxes/{s}/guards")
    Map<String, Object> guards(@PathVariable UUID s, @RequestBody Ledger.Guards guards) {
        ledger.setGuards(s, guards);
        return ledger.state(s);
    }

    @GetMapping("/api/sandboxes/{s}/accounts/{id}")
    Ledger.Account account(@PathVariable UUID s, @PathVariable String id, @RequestHeader("X-Firm") String firm) {
        return ledger.account(s, firm, id);
    }

    @PostMapping("/api/sandboxes/{s}/transfers")
    ResponseEntity<Ledger.Receipt> transfer(@PathVariable UUID s, @RequestHeader("X-Firm") String firm,
            @RequestHeader(value = "Idempotency-Key", required = false) String key,
            @RequestHeader(value = "X-Fault", required = false) String fault, @RequestBody Ledger.Request request) {
        var receipt = ledger.transfer(s, firm, key, request, "crash-after-commit".equals(fault));
        return ResponseEntity.status(receipt.replayed() ? HttpStatus.OK : HttpStatus.CREATED)
                .header("Idempotent-Replayed", String.valueOf(receipt.replayed())).body(receipt);
    }

    @PostMapping("/api/sandboxes/{s}/relay")
    Map<String, Object> relay(@PathVariable UUID s, @RequestParam(defaultValue = "false") boolean crash) {
        return ledger.relay(s, crash);
    }

    @PostMapping("/api/sandboxes/{s}/burst")
    Map<String, Object> burst(@PathVariable UUID s, @RequestHeader("X-Firm") String firm, @RequestBody Burst b) {
        return ledger.burst(s, firm, new Ledger.Request(b.from(), b.to(), b.cents()), b.count());
    }

    @ExceptionHandler(ResponseStatusException.class)
    ProblemDetail refused(ResponseStatusException e) {
        return ProblemDetail.forStatusAndDetail(e.getStatusCode(), e.getReason());
    }
}
