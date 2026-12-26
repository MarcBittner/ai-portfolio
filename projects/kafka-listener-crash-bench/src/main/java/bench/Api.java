package bench;

import bench.Bench.Draft;
import com.fasterxml.jackson.databind.ObjectMapper;
import jakarta.annotation.PostConstruct;
import jakarta.servlet.http.HttpServletRequest;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.sql.SQLException;
import java.util.List;
import java.util.Map;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;
import java.util.function.Function;
import org.slf4j.LoggerFactory;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.servlet.resource.NoResourceFoundException;

@RestController
class Api {
    private static final int MAX_BYTES = 60_000;
    /** One check at a time: the machine is small, and a check takes a second or two. */
    private final Semaphore turn = new Semaphore(1, true);
    private final Repair repair = Repair.fromEnvironment();
    private final ObjectMapper json;

    Api(ObjectMapper json) {
        this.json = json;
    }

    @PostConstruct
    void start() throws SQLException {
        Db.prepare();
        Db.clean();
    }

    @GetMapping("/health")
    ResponseEntity<Map<String, String>> health() {
        return Db.answers() ? ResponseEntity.ok(Map.of("status", "ok")) : ResponseEntity.status(503).body(Map.of("status", "no database"));
    }

    @GetMapping("/api/samples")
    ResponseEntity<Map<String, Object>> samples() {
        return ResponseEntity.ok().cacheControl(CacheControl.noStore()).body(Map.of(
                "answers", List.of(sample("answer1.java"), sample("answer2.java"), sample("answer3.java"), sample("answer4.java")),
                "schema", sample("tables.sql"), "events", sample("events.json"), "key", "paymentId"));
    }

    @PostMapping("/api/check")
    ResponseEntity<Object> check(HttpServletRequest request) throws IOException {
        return inTurn(request, d -> new Bench(d).run());
    }

    @PostMapping("/api/repair")
    ResponseEntity<Object> repair(HttpServletRequest request) throws IOException {
        return inTurn(request, repair::repair);
    }

    private ResponseEntity<Object> inTurn(HttpServletRequest request, Function<Draft, Object> work) throws IOException {
        byte[] body = request.getInputStream().readNBytes(MAX_BYTES + 1);
        if (body.length > MAX_BYTES) {
            return says(413, "This is too long. The listener may have 12000 characters, the tables and the messages 6000 each.");
        }
        Draft draft;
        try {
            draft = json.readValue(body, Draft.class);
        } catch (com.fasterxml.jackson.core.JsonProcessingException e) {
            draft = null;
        }
        if (draft == null) {
            return says(422, "Send code, schema, events and key as JSON.");
        }
        try {
            if (!turn.tryAcquire(30, TimeUnit.SECONDS)) {
                return says(429, "Other visitors are running stories. Try again in a moment.");
            }
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            return says(429, "The bench is stopping. Try again in a moment.");
        }
        try {
            return ResponseEntity.ok(work.apply(draft));
        } finally {
            turn.release();
        }
    }

    @ExceptionHandler(BadInput.class)
    ResponseEntity<Object> badInput(BadInput e) {
        return says(422, e.getMessage());
    }

    @ExceptionHandler(NoResourceFoundException.class)
    ResponseEntity<Object> notFound() {
        return says(404, "There is no page here. The bench is at /");
    }

    @ExceptionHandler(Exception.class)
    ResponseEntity<Object> wrong(Exception e) {
        if (e instanceof org.springframework.web.ErrorResponse r) {
            return says(r.getStatusCode().value(), "This address does not take this kind of request.");
        }
        LoggerFactory.getLogger(Api.class).error("Unexpected", e);
        return says(500, "The bench made a mistake here, not you. Reset the sample data and try again.");
    }

    private static ResponseEntity<Object> says(int status, String message) {
        return ResponseEntity.status(status).body(Map.of("error", message));
    }

    static String sample(String name) {
        try (var in = Api.class.getResourceAsStream("/sample/" + name)) {
            return new String(in.readAllBytes(), StandardCharsets.UTF_8);
        } catch (IOException e) {
            throw new IllegalStateException(e);
        }
    }
}
