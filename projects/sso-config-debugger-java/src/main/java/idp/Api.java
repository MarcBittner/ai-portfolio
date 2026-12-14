package idp;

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

@RestController
public class Api {
    static final ObjectMapper JSON = new ObjectMapper();

    static JsonNode sample() {
        try (InputStream in = Api.class.getResourceAsStream("/sample/customers.json")) {
            return JSON.readTree(in);
        } catch (IOException e) {
            throw new IllegalStateException(e);
        }
    }

    @GetMapping("/health")
    public Map<String, Object> health() {
        return Map.of("status", "ok", "customers", sample().size());
    }

    @GetMapping("/api/sample")
    public JsonNode samples() {
        return sample();
    }

    @PostMapping("/api/diagnose")
    public Check.Report diagnose(@RequestBody JsonNode customer) {
        return Check.run(customer);
    }

    @ExceptionHandler({IllegalArgumentException.class, java.time.format.DateTimeParseException.class, NullPointerException.class})
    @ResponseStatus(HttpStatus.BAD_REQUEST)
    public Map<String, String> bad(Exception e) {
        return Map.of("error", String.valueOf(e.getMessage()));
    }
}
