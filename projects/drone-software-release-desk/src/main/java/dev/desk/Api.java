package dev.desk;

import dev.desk.Model.NewRelease;
import dev.desk.Model.NewRollout;
import dev.desk.Model.Order;
import dev.desk.Model.Release;
import dev.desk.Model.Rollout;
import dev.desk.Model.Snapshot;
import dev.desk.Model.Telemetry;
import dev.desk.Model.UpdateResult;
import jakarta.validation.Valid;
import java.util.Map;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
public class Api {
    private final RolloutService rollouts;
    private final SampleFleet sample;
    private final Store store;

    public Api(RolloutService rollouts, SampleFleet sample, Store store) {
        this.rollouts = rollouts;
        this.sample = sample;
        this.store = store;
    }

    @GetMapping("/health")
    Map<String, String> health() {
        return Map.of("status", "ok");
    }

    @GetMapping("/api/state")
    Snapshot state(@RequestParam(required = false) String version) {
        store.heartbeat(SampleFleet.SILENT);
        return rollouts.snapshot(version);
    }

    // Called by the build pipeline.
    @PostMapping("/api/releases")
    @ResponseStatus(HttpStatus.CREATED)
    Release publish(@Valid @RequestBody NewRelease release) {
        return rollouts.publish(release);
    }

    // Called by the aircraft.
    @PostMapping("/api/drones/{id}/telemetry")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    void telemetry(@PathVariable String id, @Valid @RequestBody Telemetry telemetry) {
        rollouts.telemetry(id, telemetry);
    }

    @GetMapping("/api/drones/{id}/update-order")
    ResponseEntity<Order> order(@PathVariable String id) {
        return rollouts.openOrder(id).map(ResponseEntity::ok).orElseGet(() -> ResponseEntity.noContent().build());
    }

    @PostMapping("/api/drones/{id}/update-result")
    Rollout result(@PathVariable String id, @Valid @RequestBody UpdateResult result) {
        return rollouts.result(id, result.selfTestPassed(), result.detail());
    }

    // Called by the operator's screen.
    @PostMapping("/api/rollouts")
    @ResponseStatus(HttpStatus.CREATED)
    Rollout start(@Valid @RequestBody NewRollout rollout) {
        store.heartbeat(SampleFleet.SILENT);
        return rollouts.start(rollout.version());
    }

    @PostMapping("/api/rollouts/{id}/advance")
    Rollout advance(@PathVariable int id) {
        store.heartbeat(SampleFleet.SILENT);
        return rollouts.advance(id);
    }

    @PostMapping("/api/sample/report")
    Map<String, Integer> report() {
        return Map.of("reported", sample.report());
    }

    @PostMapping("/api/sample/reset")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    void reset() {
        sample.reset();
    }

    @ExceptionHandler(ResponseStatusException.class)
    ResponseEntity<Map<String, String>> refused(ResponseStatusException e) {
        return ResponseEntity.status(e.getStatusCode()).body(Map.of("error", String.valueOf(e.getReason())));
    }
}
