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
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Autowired;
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
    private final Repair repair;
    private final ObjectMapper json;

    @Autowired
    Api(ObjectMapper json) {
        this(json, Repair.fromEnvironment());
    }

    Api(ObjectMapper json, Repair repair) {
        this.json = json;
        this.repair = repair;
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
        return read(request, false);
    }

    @PostMapping("/api/repair")
    ResponseEntity<Object> repair(HttpServletRequest request) throws IOException {
        return read(request, true);
    }

    private ResponseEntity<Object> read(HttpServletRequest request, boolean repairs) throws IOException {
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
        return ResponseEntity.ok(answer(draft, repairs));
    }

    Object answer(Draft draft, boolean repairs) {
        return repairs ? repair.repair(draft) : new Bench(draft).run();
    }

    @ExceptionHandler(Busy.class)
    ResponseEntity<Object> busy(Busy e) {
        return says(429, e.getMessage());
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
