package dev.loaddesk;

import jakarta.validation.Valid;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
public class Api {
    public record Row(Program program, RunResult latest) {
    }

    private final Ingest ingest;
    private final Map<String, RunResult> latest = new ConcurrentHashMap<>();

    Api(Ingest ingest) {
        this.ingest = ingest;
    }

    @GetMapping("/health")
    Map<String, String> health() {
        return Map.of("status", "ok");
    }

    @GetMapping("/api/programs")
    List<Row> programs() {
        return Program.ALL.stream().map(p -> new Row(p, latest.get(p.id()))).toList();
    }

    /** One run at a time: the runs share the tables they measure. */
    @PostMapping("/api/programs/{id}/runs")
    synchronized RunResult run(@PathVariable String id, @Valid @RequestBody Design design) {
        Program program = Program.ALL.stream().filter(p -> p.id().equals(id)).findFirst()
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "no such program"));
        RunResult result = Readiness.judge(program, design, ingest.run(design));
        latest.put(id, result);
        return result;
    }

    @PostMapping("/api/reset")
    synchronized List<Row> reset() {
        latest.clear();
        return programs();
    }
}
