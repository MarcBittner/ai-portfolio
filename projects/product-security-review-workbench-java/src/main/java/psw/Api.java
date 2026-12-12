package psw;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.io.InputStream;
import java.util.Map;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;
import psw.Model.Report;
import psw.Model.RunIn;

@RestController
public class Api {
    static final ObjectMapper JSON = new ObjectMapper();

    static JsonNode resource(String name) {
        try (InputStream in = Api.class.getResourceAsStream("/sample/" + name)) {
            return JSON.readTree(in);
        } catch (IOException e) {
            throw new IllegalStateException(e);
        }
    }

    @GetMapping("/health")
    public Map<String, Object> health() {
        return Map.of("status", "ok", "cra_requirements", Cra.ANNEX.size(), "gateway", gateway() != null);
    }

    @GetMapping("/api/sample")
    public Map<String, Object> sample() {
        return Map.of("product", resource("product.json"), "sarif", resource("sarif.json"),
                "sbom", resource("sbom.cdx.json"), "secrets", resource("secrets.json"),
                "waivers", resource("waivers.json"), "asOf", "2026-12-11");
    }

    @PostMapping("/api/run")
    public Report run(@RequestBody RunIn in) {
        return Triage.run(in);
    }

    @PostMapping("/api/summary")
    public Map<String, Object> summary(@RequestBody RunIn in) {
        return Llm.summarize(Triage.run(in), gateway());
    }

    static String gateway() {
        String u = System.getenv("LLM_GATEWAY_URL");
        return u == null || u.isBlank() ? null : u;
    }

    @ExceptionHandler({IllegalArgumentException.class, java.time.format.DateTimeParseException.class})
    @ResponseStatus(HttpStatus.BAD_REQUEST)
    public Map<String, String> bad(Exception e) {
        return Map.of("error", e.getMessage());
    }
}
