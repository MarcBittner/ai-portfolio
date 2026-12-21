package intake;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.List;
import java.util.Map;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

@Component
public class Llm {
    public record Reply(String text, String tier, String label) {}

    private final String base;
    private final ObjectMapper mapper = new ObjectMapper();
    private final HttpClient http = HttpClient.newBuilder().connectTimeout(Duration.ofSeconds(5)).build();

    public Llm(@Value("${LLM_GATEWAY_URL:}") String base) {
        this.base = base;
    }

    public Reply chat(String system, String prompt, String visitor, int maxTokens) {
        if (base == null || base.isBlank()) return null;
        try {
            String body = mapper.writeValueAsString(Map.of("max_tokens", maxTokens, "messages", List.of(
                    Map.of("role", "system", "content", system), Map.of("role", "user", "content", prompt))));
            HttpRequest req = HttpRequest.newBuilder(URI.create(base.replaceAll("/+$", "") + "/v1/chat/completions"))
                    .timeout(Duration.ofSeconds(45)).header("content-type", "application/json").header("x-visitor-id", visitor)
                    .POST(HttpRequest.BodyPublishers.ofString(body)).build();
            HttpResponse<String> res = http.send(req, HttpResponse.BodyHandlers.ofString());
            if (res.statusCode() != 200) return null;
            JsonNode j = mapper.readTree(res.body());
            return new Reply(j.at("/choices/0/message/content").asText(""), j.path("x_tier").asText("unknown"), j.path("x_label").asText(""));
        } catch (Exception e) {
            return null;
        }
    }

    public JsonNode json(String text) {
        try {
            int s = text.indexOf('{'), e = text.lastIndexOf('}');
            return s < 0 || e <= s ? null : mapper.readTree(text.substring(s, e + 1));
        } catch (Exception ex) {
            return null;
        }
    }
}
