package demo.voice;

import java.util.List;
import java.util.Map;
import java.util.concurrent.Semaphore;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
public class Api {
    private final CallerSimulator simulator;
    private final CallStore store;
    private final JdbcTemplate db;
    // Visitors share one set of agents, so scenarios run one at a time to keep each result readable.
    private final Semaphore line = new Semaphore(1, true);

    public Api(CallerSimulator simulator, CallStore store, JdbcTemplate db) {
        this.simulator = simulator;
        this.store = store;
        this.db = db;
    }

    @GetMapping("/health")
    Map<String, Object> health() {
        db.queryForObject("SELECT 1", Integer.class);
        return Map.of("status", "ok");
    }

    @PostMapping("/api/scenarios/{name}")
    Map<String, Object> run(@PathVariable String name, @RequestParam(defaultValue = "false") boolean symmetricRtp)
            throws Exception {
        CallerSimulator.Scenario scenario;
        try {
            scenario = CallerSimulator.Scenario.valueOf(name.toUpperCase().replace('-', '_'));
        } catch (IllegalArgumentException e) {
            throw new ResponseStatusException(HttpStatus.NOT_FOUND, "unknown scenario");
        }
        if (!line.tryAcquire(20, java.util.concurrent.TimeUnit.SECONDS)) {
            throw new ResponseStatusException(HttpStatus.TOO_MANY_REQUESTS, "busy with other calls, try again");
        }
        try {
            store.releaseAbandoned();
            List<Long> ids = scenario == CallerSimulator.Scenario.BURST
                ? simulator.burst(12)
                : List.of(simulator.call(scenario, symmetricRtp));
            return Map.of("callIds", ids);
        } finally {
            line.release();
        }
    }

    @GetMapping("/api/calls")
    List<Map<String, Object>> calls() {
        return store.recent();
    }

    @GetMapping("/api/calls/{id}")
    Map<String, Object> call(@PathVariable long id) {
        var found = store.detail(id);
        if (found == null) throw new ResponseStatusException(HttpStatus.NOT_FOUND, "no such call");
        return found;
    }

    @GetMapping("/api/queues")
    Map<String, Object> queues() {
        return store.queues();
    }

    @PostMapping("/api/reset")
    Map<String, Object> reset() throws InterruptedException {
        line.acquire();
        try {
            store.reset();
            return Map.of("status", "ok");
        } finally {
            line.release();
        }
    }
}
