package mergecheck.web;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;
import java.util.function.Supplier;
import mergecheck.Bench;
import mergecheck.Unsupported;
import mergecheck.Workshop;
import org.springframework.core.io.ClassPathResource;
import org.springframework.http.CacheControl;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class Api {
    public record Ask(String source, String schema, String events, String trial) {
        Bench.Input input() {
            return new Bench.Input(source, schema, events);
        }
    }

    private static final class Busy extends RuntimeException {
    }

    // One bench at a time: two would not fit into the memory of the container.
    private final Semaphore bench = new Semaphore(1, true);
    private final ModelWriter model;

    public Api(ModelWriter model) {
        this.model = model;
    }

    @GetMapping("/health")
    public Map<String, String> health() {
        return Map.of("status", "ok");
    }

    @GetMapping("/api/sample")
    public ResponseEntity<Bench.Input> sample() throws IOException {
        return fresh(new Bench.Input(file("StockListener.java"), file("schema.sql"), file("events.jsonl")));
    }

    @PostMapping("/api/check")
    public ResponseEntity<Bench.Report> check(@RequestBody Ask ask) {
        return fresh(alone(() -> new Bench(ask.input()).report()));
    }

    @PostMapping("/api/replay")
    public ResponseEntity<Bench.Replay> replay(@RequestBody Ask ask) {
        return fresh(alone(() -> new Bench(ask.input()).replay(ask.trial())));
    }

    @PostMapping("/api/repair")
    public ResponseEntity<Workshop.Offer> repair(@RequestBody Ask ask) {
        Workshop.Draft draft = null;
        if (model.connected()) {
            Bench.Report report = alone(() -> new Bench(ask.input()).report());
            // The model may take its time. Nobody else waits for it.
            if (!report.merge()) draft = model.write(ask.input(), report);
        }
        Workshop.Draft written = draft;
        return fresh(alone(() -> Workshop.next(ask.input(), written == null ? null : (in, r) -> written)));
    }

    private <T> T alone(Supplier<T> work) {
        try {
            if (!bench.tryAcquire(25, TimeUnit.SECONDS)) throw new Busy();
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new Busy();
        }
        try {
            return work.get();
        } catch (StackOverflowError e) {
            throw new Unsupported("The handler is nested too deeply for the bench.");
        } catch (OutOfMemoryError e) {
            throw new Unsupported("This needs more memory than the bench has. Use fewer rows.");
        } finally {
            bench.release();
        }
    }

    private static <T> ResponseEntity<T> fresh(T body) {
        return ResponseEntity.ok().cacheControl(CacheControl.noStore()).body(body);
    }

    private static String file(String name) throws IOException {
        return new ClassPathResource("sample/" + name).getContentAsString(StandardCharsets.UTF_8);
    }

    @ExceptionHandler(Unsupported.class)
    ResponseEntity<Map<String, String>> unsupported(Unsupported e) {
        return ResponseEntity.unprocessableEntity().body(Map.of("error", e.getMessage()));
    }

    @ExceptionHandler(Busy.class)
    ResponseEntity<Map<String, String>> busy() {
        return ResponseEntity.status(HttpStatus.CONFLICT).body(Map.of("error", "The bench is busy with another visitor. Try again in a moment."));
    }

    @ExceptionHandler(HttpMessageNotReadableException.class)
    ResponseEntity<Map<String, String>> unreadable() {
        return ResponseEntity.badRequest().body(Map.of("error", "The request could not be read."));
    }
}
