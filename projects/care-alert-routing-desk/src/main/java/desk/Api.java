package desk;

import java.util.List;
import java.util.Map;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
public class Api {
    private final Desk desk;

    Api(Desk desk) {
        this.desk = desk;
    }

    record Facility(String code, String name) {}

    record PatientChoice(int patientId) {}

    record Move(String state) {}

    @GetMapping("/health")
    Map<String, String> health() {
        return Map.of("status", "ok");
    }

    @GetMapping("/api/board")
    Map<String, Object> board() {
        return desk.board();
    }

    @GetMapping("/api/samples")
    List<Map<String, String>> samples() {
        return desk.samples();
    }

    @PostMapping(value = "/api/messages", consumes = "text/plain")
    Desk.Receipt receive(@RequestBody String raw) {
        return desk.receive(raw);
    }

    @GetMapping("/api/messages/{id}")
    Map<String, Object> trace(@PathVariable int id) {
        return desk.trace(id);
    }

    @PostMapping("/api/facilities")
    List<Desk.Receipt> register(@RequestBody Facility f) {
        return desk.registerFacility(f.code(), f.name());
    }

    @PostMapping("/api/messages/{id}/patient")
    Desk.Receipt choose(@PathVariable int id, @RequestBody PatientChoice choice) {
        return desk.choosePatient(id, choice.patientId());
    }

    @PostMapping("/api/alerts/{id}/state")
    void move(@PathVariable int id, @RequestBody Move move) {
        desk.move(id, move.state());
    }

    @PostMapping("/api/reset")
    void reset() {
        desk.reset();
    }

    @ExceptionHandler(ResponseStatusException.class)
    ResponseEntity<Map<String, String>> problem(ResponseStatusException e) {
        return ResponseEntity.status(e.getStatusCode()).body(Map.of("error", String.valueOf(e.getReason())));
    }
}
