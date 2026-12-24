package blindspots.server;

import com.fasterxml.jackson.databind.JsonNode;
import java.time.Duration;
import java.util.List;
import java.util.Map;
import org.springframework.core.env.Environment;
import org.springframework.http.ResponseEntity;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;

/** Keeps nothing between requests: the browser holds the visitor's code. */
@RestController
class Api {
    private static final int MOST_CHARACTERS = 20_000;

    private final Samples samples;
    private final Worker worker;
    private final TicketReader reader;

    Api(Samples samples, Worker worker, Environment env) {
        this.samples = samples;
        this.worker = worker;
        this.reader = new TicketReader(Gateway.at(env.getProperty("LLM_GATEWAY_URL"), env.getProperty("LLM_MODEL"),
            env.getProperty("LLM_API_KEY"), Duration.ofSeconds(env.getProperty("LLM_TIMEOUT", Integer.class, 20))));
    }

    record CheckRequest(String before, String after, String tests) {}

    record TestRequest(String tests, String method, String call, String kind, String expected, List<String> imports) {}

    @GetMapping("/health")
    Map<String, String> health() {
        return Map.of("status", "ok");
    }

    @GetMapping("/api/samples")
    List<Samples.Sample> samples() {
        return samples.all();
    }

    @PostMapping("/api/check")
    JsonNode check(@RequestBody CheckRequest r) {
        need("the new code", r.after());
        need("the tests", r.tests());
        return worker.check(r.before() == null ? "" : fits("the old code", r.before()), r.after(), r.tests());
    }

    @PostMapping("/api/tests")
    Map<String, String> addTest(@RequestBody TestRequest r) {
        need("the tests", r.tests());
        need("the call", r.call());
        need("the expected answer", r.expected());
        if (r.method() == null || !r.method().matches("\\w{1,100}") || r.expected().matches("(?s).*[\\n;].*")
            || r.kind() == null || !r.kind().matches("returns|throws")) {
            throw new Refusal(422, "Write the expected answer as one Java value, for example 500L or \"stop\".");
        }
        if (r.imports() != null && r.imports().stream().anyMatch(i -> i == null || !i.matches("\\w+(\\.\\w+)+"))) {
            throw new Refusal(422, "An import must be the full name of a class.");
        }
        return Map.of("tests", TestWriter.add(r.tests(), r.method(), r.call(), r.kind(), r.expected().strip(),
            r.imports() == null ? List.of() : r.imports()));
    }

    @PostMapping("/api/ticket")
    TicketReader.Reading ticket(@RequestBody TicketReader.Question q) {
        need("the ticket", q.ticket());
        need("the changed line", q.line());
        if (q.ticket().isBlank()) {
            throw new Refusal(422, "There is no ticket text to read.");
        }
        return reader.read(new TicketReader.Question(q.ticket(), q.line(), q.otherLine(), q.call(),
            q.params() == null ? Map.of() : q.params(), q.codeAnswer(), q.otherAnswer()));
    }

    private static void need(String what, String text) {
        if (text == null) {
            throw new Refusal(422, "The request is missing " + what + ".");
        }
        fits(what, text);
    }

    private static String fits(String what, String text) {
        if (text.length() > MOST_CHARACTERS) {
            throw new Refusal(422, "Too long: " + what + " may have up to 20,000 characters.");
        }
        return text;
    }

    @ExceptionHandler
    ResponseEntity<Map<String, String>> refused(Refusal e) {
        return ResponseEntity.status(e.status).body(Map.of("error", e.getMessage()));
    }

    @ExceptionHandler
    ResponseEntity<Map<String, String>> unreadable(HttpMessageNotReadableException e) {
        return ResponseEntity.status(422).body(Map.of("error", "The request is not valid JSON."));
    }
}
