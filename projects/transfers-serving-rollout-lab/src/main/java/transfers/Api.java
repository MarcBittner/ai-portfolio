package transfers;

import java.util.Map;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class Api {
    private final Platform platform;
    private final Rollout rollout;
    private final Roadmap roadmap;

    public Api(Platform platform, Rollout rollout, Roadmap roadmap) {
        this.platform = platform;
        this.rollout = rollout;
        this.roadmap = roadmap;
    }

    public record ValidateReq(String scenario) {}

    @GetMapping("/health")
    public Map<String, Object> health() {
        return Map.of("status", "ok", "project", "transfers-serving-rollout-lab",
                "transfers", platform.stats().expectedTransfers());
    }

    @GetMapping("/api/portfolio")
    public Platform.Portfolio portfolio() {
        return platform.portfolio();
    }

    @PostMapping("/api/validate")
    public Validator.Validation validate(@RequestBody ValidateReq req) {
        if (req == null || req.scenario() == null) throw new IllegalArgumentException("scenario is required");
        return rollout.recordValidation(Validator.run(platform.dataset(), req.scenario()));
    }

    @GetMapping("/api/rollout")
    public Rollout.State rolloutState() {
        return rollout.state();
    }

    @PostMapping("/api/rollout/advance")
    public ResponseEntity<Rollout.AdvanceResult> advance() {
        Rollout.AdvanceResult r = rollout.advance();
        return ResponseEntity.status(r.ok() ? HttpStatus.OK : HttpStatus.CONFLICT).body(r);
    }

    @PostMapping("/api/rollout/rollback")
    public ResponseEntity<Rollout.AdvanceResult> rollback() {
        Rollout.AdvanceResult r = rollout.rollback();
        return ResponseEntity.status(r.ok() ? HttpStatus.OK : HttpStatus.CONFLICT).body(r);
    }

    @PostMapping("/api/query")
    public Platform.QueryResult query(@RequestBody Platform.QueryReq req) {
        return platform.query(req);
    }

    @PostMapping("/api/roadmap/plan")
    public Roadmap.Plan plan(@RequestBody(required = false) Roadmap.PlanReq req) {
        return roadmap.plan(req);
    }

    @PostMapping("/api/reset")
    public Rollout.State reset() {
        rollout.reset();
        return rollout.state();
    }

    @ExceptionHandler({IllegalArgumentException.class, HttpMessageNotReadableException.class})
    @ResponseStatus(HttpStatus.BAD_REQUEST)
    public Map<String, String> bad(Exception e) {
        return Map.of("error", e.getMessage() == null ? "bad request" : e.getMessage());
    }
}
