package dev.fanout;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.List;
import java.util.Map;
import org.springframework.stereotype.Component;

/** OpenAI-compatible chat endpoint named by LLM_GATEWAY_URL. Returns null when no model can answer. */
@Component
public class Model {
    public record Reply(String text, String label) {}

    private final String url = System.getenv("LLM_GATEWAY_URL");
    private final HttpClient http = HttpClient.newBuilder().connectTimeout(Duration.ofSeconds(5)).build();
    private final ObjectMapper json = new ObjectMapper();

    public Reply chat(String system, String prompt) {
        if (url == null || url.isBlank()) {
            return null;
        }
        try {
            String body = json.writeValueAsString(Map.of("max_tokens", 160, "messages", List.of(
                    Map.of("role", "system", "content", system), Map.of("role", "user", "content", prompt))));
            HttpResponse<String> response = http.send(HttpRequest.newBuilder(URI.create(url.replaceAll("/+$", "")
                            + "/v1/chat/completions"))
                    .timeout(Duration.ofSeconds(30))
                    .header("content-type", "application/json")
                    .header("user-agent", "order-event-fanout-console")
                    .POST(HttpRequest.BodyPublishers.ofString(body)).build(), HttpResponse.BodyHandlers.ofString());
            JsonNode reply = json.readTree(response.body());
            if (response.statusCode() != 200 || reply.path("x_tier").asText().equals("offline")) {
                return null;
            }
            String text = reply.path("choices").path(0).path("message").path("content").asText().strip();
            return text.isEmpty() ? null : new Reply(text, reply.path("x_label").asText("language model"));
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            return null;
        } catch (Exception e) {
            return null;
        }
    }
}
