package matcher;

import java.util.List;
import java.util.Map;
import org.springframework.http.ResponseEntity;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
public class Api {
    record Decision(String visitId) {}

    private final Store store;
    private final Sync sync;
    private final JdbcClient db;

    Api(Store store, Sync sync, JdbcClient db) {
        this.store = store;
        this.sync = sync;
        this.db = db;
    }

    @GetMapping("/health")
    Map<String, Object> health() {
        db.sql("SELECT 1").query(Integer.class).single();
        return Map.of("status", "ok");
    }

    @GetMapping("/api/board")
    Map<String, Object> board() {
        return store.board();
    }

    @PostMapping("/api/pull")
    List<Sync.Result> pull() {
        return sync.pullAll();
    }

    @PostMapping("/api/reviews/{id}/decision")
    Map<String, Object> decide(@PathVariable long id, @RequestBody Decision decision) {
        store.decide(id, decision.visitId());
        return store.board();
    }

    @PostMapping("/api/reset")
    Map<String, Object> reset() {
        store.reset();
        return store.board();
    }

    @ExceptionHandler(ResponseStatusException.class)
    ResponseEntity<Map<String, String>> refused(ResponseStatusException e) {
        return ResponseEntity.status(e.getStatusCode()).body(Map.of("error", String.valueOf(e.getReason())));
    }
}
