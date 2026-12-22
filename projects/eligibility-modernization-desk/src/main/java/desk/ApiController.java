package desk;

import io.swagger.v3.oas.annotations.Operation;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;
import java.util.Map;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;

@RestController
class ApiController {
    record ResolveRequest(boolean fixNewService, @Size(max = 200) String note) {
    }

    record RouteRequest(boolean newService) {
    }

    record DownstreamRequest(boolean up) {
    }

    record Application(@NotBlank @Size(max = 40) String name, @NotNull @Valid Facts facts) {
    }

    private final DeskService desk;

    ApiController(DeskService desk) {
        this.desk = desk;
    }

    @GetMapping("/health")
    Map<String, String> health() {
        return Map.of("status", "ok");
    }

    @Operation(summary = "Replay every application through both engines and compare")
    @GetMapping("/api/state")
    Views.State state() {
        return desk.state();
    }

    @Operation(summary = "Resolve a difference between the engines")
    @PostMapping("/api/differences/{area}")
    Views.State resolve(@PathVariable Area area, @Valid @RequestBody ResolveRequest body) {
        desk.resolve(area, body.fixNewService(), body.note());
        return desk.state();
    }

    @Operation(summary = "Send live decisions to the new service, or roll back")
    @PostMapping("/api/routing")
    Views.State route(@RequestBody RouteRequest body) {
        desk.route(body.newService());
        return desk.state();
    }

    @Operation(summary = "Decide a new application and queue the enrollment event")
    @PostMapping("/api/applications")
    Views.State enroll(@Valid @RequestBody Application body) {
        desk.enroll(body.name(), body.facts());
        return desk.state();
    }

    @Operation(summary = "Simulate the downstream records system being up or down")
    @PostMapping("/api/downstream")
    Views.State downstream(@RequestBody DownstreamRequest body) {
        desk.downstream(body.up());
        return desk.state();
    }

    @Operation(summary = "Send parked enrollment events again")
    @PostMapping("/api/events/replay")
    Views.State replay() {
        desk.replayParked();
        return desk.state();
    }

    @PostMapping("/api/reset")
    Views.State reset() {
        desk.reset();
        return desk.state();
    }
}
