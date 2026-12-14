package olap;

import java.util.List;
import java.util.Map;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class Api {
    static final Store STORE = new Store(30_000);

    static {
        STORE.ingest(new Store.Spec("MINUTE", List.of("service", "level")));
    }

    @GetMapping("/health")
    public Map<String, Object> health() {
        return Map.of("status", "ok", "events", STORE.report().rawRows());
    }

    @GetMapping("/api/datasource")
    public Store.Report datasource() {
        return STORE.report();
    }

    @PostMapping("/api/ingest")
    public Store.Report ingest(@RequestBody Store.Spec spec) {
        return STORE.ingest(spec);
    }

    @PostMapping("/api/query")
    public Store.Result query(@RequestBody Store.Q q) {
        return STORE.query(q);
    }

    @ExceptionHandler({IllegalArgumentException.class, IllegalStateException.class, java.time.format.DateTimeParseException.class})
    @ResponseStatus(HttpStatus.BAD_REQUEST)
    public Map<String, String> bad(Exception e) {
        return Map.of("error", String.valueOf(e.getMessage()));
    }
}
