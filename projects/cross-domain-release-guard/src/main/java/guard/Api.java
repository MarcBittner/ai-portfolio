package guard;

import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

import java.util.List;
import java.util.Map;

@RestController
class Api {
    private final Desk desk;

    Api(Desk desk) {
        this.desk = desk;
    }

    @GetMapping("/health")
    Map<String, String> health() {
        return Map.of("status", "ok");
    }

    @GetMapping("/api/state")
    Map<String, Object> state() {
        return Map.of("transfers", desk.list(), "policy", desk.policy(), "chainIntact", desk.chainIntact());
    }

    @GetMapping("/api/transfers/{id}/trace")
    List<AuditEntry> trace(@PathVariable long id) {
        return desk.trace(id);
    }

    @PostMapping("/api/transfers")
    Transfer submit(@RequestBody Message m) {
        if (blank(m.filename()) || m.filename().length() > 100 || blank(m.declaredType()) || m.declaredType().length() > 10
                || blank(m.marking()) || m.marking().length() > 20 || m.body() == null || m.body().length() > 10_000) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST,
                    "Give a file name, type, marking and content of at most 10,000 characters.");
        }
        return desk.submit(m);
    }

    @PostMapping("/api/transfers/{id}/replay")
    Transfer replay(@PathVariable long id) {
        return desk.replay(id);
    }

    @PostMapping("/api/acceptance")
    List<Acceptance.Result> acceptance(@RequestBody Policy draft) {
        return Acceptance.run(valid(draft));
    }

    @PostMapping("/api/promote")
    Policy promote(@RequestBody Policy draft) {
        return desk.promote(valid(draft));
    }

    @PostMapping("/api/load")
    Load.Report load() {
        return Load.run(desk.policy(), 5_000);
    }

    @PostMapping("/api/reset")
    Map<String, String> reset() {
        desk.reset();
        return Map.of("status", "reset");
    }

    @ExceptionHandler(ResponseStatusException.class)
    ResponseEntity<Map<String, String>> refused(ResponseStatusException e) {
        return ResponseEntity.status(e.getStatusCode()).body(Map.of("error", String.valueOf(e.getReason())));
    }

    private static boolean blank(String s) {
        return s == null || s.isBlank();
    }

    /** The draft comes from a shared public page, so only the two editable fields may differ from the defaults. */
    private static Policy valid(Policy d) {
        if (d.termMatch() == null || d.blockedTerms() == null || d.blockedTerms().size() > 10
                || d.blockedTerms().stream().anyMatch(t -> blank(t) || t.length() > 40)) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Up to 10 blocked terms of 40 characters each.");
        }
        Policy base = Policy.initial();
        return new Policy(base.maxMarking(), base.allowedTypes(), d.blockedTerms(), d.termMatch(), base.maxBytes(), base.maxEncodedRun());
    }
}
