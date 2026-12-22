package channel;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.util.Map;
import org.springframework.core.io.ClassPathResource;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtEncoder;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
public class Api {
    private final Hub hub;
    private final JwtEncoder encoder;
    private final ObjectMapper json;

    Api(Hub hub, JwtEncoder encoder, ObjectMapper json) {
        this.hub = hub;
        this.encoder = encoder;
        this.json = json;
    }

    record LinkRequest(String source, String localPatient, String personId) {}

    @GetMapping("/health")
    Map<String, String> health() {
        return Map.of("status", "ok");
    }

    @PostMapping("/demo/token/{client}")
    Map<String, String> token(@PathVariable String client) {
        if (!Security.CLIENTS.containsKey(client)) {
            throw new ResponseStatusException(HttpStatus.NOT_FOUND);
        }
        return Map.of("access_token", Security.token(encoder, client), "scope", Security.CLIENTS.get(client).scope());
    }

    @GetMapping("/demo/bundle/{source}")
    JsonNode sample(@PathVariable String source) throws IOException {
        if (!source.equals("lakeside") && !source.equals("hillcrest")) {
            throw new ResponseStatusException(HttpStatus.NOT_FOUND);
        }
        try (var in = new ClassPathResource("bundles/" + source + ".json").getInputStream()) {
            return json.readTree(in);
        }
    }

    @GetMapping("/demo/state")
    Map<String, Object> state() {
        return Map.of("outbox", hub.outbox(), "emrReceived", hub.emrReceived(), "offline", hub.offline());
    }

    @PostMapping("/demo/emr/{source}/{mode}")
    Map<String, Object> emr(@PathVariable String source, @PathVariable String mode) {
        if (!(source.equals("lakeside") || source.equals("hillcrest"))
                || !(mode.equals("online") || mode.equals("offline"))) {
            throw new ResponseStatusException(HttpStatus.NOT_FOUND);
        }
        hub.setOnline(source, mode.equals("online"));
        return state();
    }

    @PostMapping("/demo/reset")
    void reset() {
        hub.reset();
    }

    @PostMapping("/api/feeds/{source}/bundle")
    Object ingest(@PathVariable String source, @RequestBody JsonNode bundle, @AuthenticationPrincipal Jwt jwt) {
        if (!source.equals(jwt.getClaimAsString("source"))) {
            deny(jwt, "write " + source + " feed", "denied: token is for another health system");
        }
        var out = hub.ingest(source, bundle);
        hub.record(jwt.getSubject(), "deliver " + out.size() + " resources to " + source, "allowed");
        return out;
    }

    @GetMapping("/api/patients/{id}/timeline")
    Object timeline(@PathVariable String id, @AuthenticationPrincipal Jwt jwt) {
        own(id, jwt, "read timeline of " + id);
        return Map.of("patient", hub.person(id), "items", hub.timeline(id));
    }

    @PostMapping("/api/patients/{id}/appointments/{source}/{appointment}/confirm")
    Hub.Writeback confirm(@PathVariable String id, @PathVariable String source,
                          @PathVariable String appointment, @AuthenticationPrincipal Jwt jwt) {
        own(id, jwt, "confirm " + appointment);
        var w = hub.confirm(id, source, appointment);
        hub.record(jwt.getSubject(), "confirm " + source + " appointment " + appointment, "allowed");
        return w;
    }

    @GetMapping("/api/identity/held")
    Object held() {
        return hub.held();
    }

    @PostMapping("/api/identity/links")
    void link(@RequestBody LinkRequest r, @AuthenticationPrincipal Jwt jwt) {
        String what = "link " + r.source() + " " + r.localPatient() + " to " + r.personId();
        try {
            hub.link(r.source(), r.localPatient(), r.personId());
        } catch (IllegalStateException e) {
            hub.record(jwt.getSubject(), what, "refused: birth date mismatch");
            throw e;
        }
        hub.record(jwt.getSubject(), what, "allowed");
    }

    @GetMapping("/api/audit")
    Object audit() {
        return hub.audit();
    }

    private void own(String id, Jwt jwt, String action) {
        if (!id.equals(jwt.getClaimAsString("patient"))) {
            deny(jwt, action, "denied: token is for another patient");
        }
    }

    private void deny(Jwt jwt, String action, String reason) {
        hub.record(jwt.getSubject(), action, reason);
        throw new ResponseStatusException(HttpStatus.FORBIDDEN, reason);
    }

    @ExceptionHandler(ResponseStatusException.class)
    ResponseEntity<Map<String, String>> status(ResponseStatusException e) {
        return ResponseEntity.status(e.getStatusCode()).body(Map.of("error", String.valueOf(e.getReason())));
    }

    @ExceptionHandler(IllegalArgumentException.class)
    ResponseEntity<Map<String, String>> bad(IllegalArgumentException e) {
        return ResponseEntity.badRequest().body(Map.of("error", e.getMessage()));
    }

    @ExceptionHandler(IllegalStateException.class)
    ResponseEntity<Map<String, String>> conflict(IllegalStateException e) {
        return ResponseEntity.status(HttpStatus.CONFLICT).body(Map.of("error", e.getMessage()));
    }
}
