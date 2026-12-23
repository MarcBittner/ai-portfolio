package dev.playcheck;

import jakarta.validation.Valid;
import jakarta.validation.constraints.DecimalMax;
import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;
import java.math.BigDecimal;
import java.util.List;
import java.util.Map;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class Api {
    public record PlayRequest(
            @NotNull @Pattern(regexp = "A-\\d{4}") String accountId,
            @NotNull @Pattern(regexp = "[A-Z]{2}") String state,
            @NotNull @DecimalMin("1") @DecimalMax("10000") BigDecimal stake,
            Providers.Fault fault) {}

    private final PlayService play;

    public Api(PlayService play) {
        this.play = play;
    }

    @GetMapping("/health")
    Map<String, String> health() {
        play.accounts();
        return Map.of("status", "ok");
    }

    @GetMapping("/api/accounts")
    List<Account> accounts() {
        return play.accounts();
    }

    @PostMapping("/api/play-checks")
    PlayService.Decision check(@RequestHeader("Idempotency-Key") String key, @Valid @RequestBody PlayRequest r) {
        if (key.isBlank() || key.length() > 80) {
            throw new org.springframework.web.server.ResponseStatusException(
                    org.springframework.http.HttpStatus.BAD_REQUEST, "Idempotency-Key must be 1 to 80 characters");
        }
        return play.check(key, r.accountId(), r.state(), r.stake(), r.fault() == null ? Providers.Fault.NONE : r.fault());
    }

    @PostMapping("/api/accounts/{id}/self-exclusion")
    void selfExclude(@PathVariable String id) {
        play.selfExclude(id);
    }

    @GetMapping("/api/decisions")
    List<Map<String, Object>> decisions() {
        return play.decisions();
    }

    @GetMapping("/api/events")
    List<Map<String, Object>> events() {
        return play.events();
    }

    @PostMapping("/api/reset")
    void reset() {
        play.reset();
    }
}
