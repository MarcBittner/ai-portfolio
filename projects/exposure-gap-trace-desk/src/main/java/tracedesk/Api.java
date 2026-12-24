package tracedesk;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;
import java.util.function.Supplier;
import org.springframework.core.io.ClassPathResource;
import org.springframework.http.ResponseEntity;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;

/** The server keeps nothing between two requests. The browser sends the files, the rules and the finished messages each time. */
@RestController
class Api {
    record Pick(String person, String item) {}

    record Ask(Map<String, String> files, Rules rules, List<String> done, Pick pick, boolean stop, boolean again) {
        Rules theRules() {
            return rules == null ? Rules.TODAY : rules;
        }

        List<String> theDone() {
            if (done == null) return List.of();
            if (done.contains(null)) throw new Invalid("done", null, "There is no message with that ID.");
            return done.stream().distinct().toList();
        }

        Trace trace() {
            if (files == null) throw new Invalid("files", null, "The source files are missing.");
            return new Trace(Reader.read(files));
        }
    }

    record Problem(String message, String file, Integer line) {}

    static class Busy extends RuntimeException {}

    private final Semaphore turns = new Semaphore(2);

    @GetMapping("/health")
    Map<String, String> health() {
        return Map.of("status", "ok");
    }

    @GetMapping("/api/sample")
    Map<String, String> sample() throws IOException {
        Map<String, String> out = new LinkedHashMap<>();
        for (String name : Reader.FILES) out.put(name, new ClassPathResource("sample/" + name).getContentAsString(StandardCharsets.UTF_8));
        return out;
    }

    @PostMapping("/api/trace")
    Trace.Report trace(@RequestBody Ask ask) {
        return inTurn(() -> ask.trace().report(ask.theRules(), ask.theDone(), ask.pick() == null ? null : ask.pick().person(), ask.pick() == null ? null : ask.pick().item()));
    }

    @PostMapping("/api/replay")
    Trace.Replayed replay(@RequestBody Ask ask) {
        return inTurn(() -> ask.trace().replay(ask.theRules(), ask.theDone(), ask.stop(), ask.again()));
    }

    private <T> T inTurn(Supplier<T> work) {
        try {
            if (!turns.tryAcquire(15, TimeUnit.SECONDS)) throw new Busy();
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new Busy();
        }
        try {
            return work.get();
        } finally {
            turns.release();
        }
    }

    @ExceptionHandler
    ResponseEntity<Problem> invalid(Invalid e) {
        return ResponseEntity.unprocessableEntity().body(new Problem(e.getMessage(), e.file, e.line));
    }

    @ExceptionHandler
    ResponseEntity<Problem> refused(Trace.Refused e) {
        return ResponseEntity.status(409).body(new Problem(e.getMessage(), null, null));
    }

    @ExceptionHandler
    ResponseEntity<Problem> busy(Busy e) {
        return ResponseEntity.status(429).body(new Problem("Other traces are running. Try again in a moment.", null, null));
    }

    @ExceptionHandler
    ResponseEntity<Problem> unreadable(HttpMessageNotReadableException e) {
        for (Throwable t = e; t != null; t = t.getCause()) {
            if (t instanceof BodyLimit.TooLarge) return ResponseEntity.status(413).body(new Problem("The files are too large. All five together may have 1.5 MB.", null, null));
            if (t instanceof Invalid i) return invalid(i);
        }
        return ResponseEntity.badRequest().body(new Problem("The request could not be read.", null, null));
    }
}
