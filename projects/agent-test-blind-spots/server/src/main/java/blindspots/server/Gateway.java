package blindspots.server;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.List;
import java.util.Map;

/** One question to a model behind an OpenAI-compatible address. */
interface Gateway {
    String ask(String system, String prompt) throws IOException;

    /** null when no address is set. */
    static Gateway at(String url, String model, String key, Duration timeout) {
        if (url == null || url.isBlank()) {
            return null;
        }
        String base = url.strip().replaceAll("/+$", "").replaceAll("/v1$", "");
        ObjectMapper json = new ObjectMapper();
        HttpClient http = HttpClient.newBuilder().version(HttpClient.Version.HTTP_1_1).connectTimeout(Duration.ofSeconds(5)).build();
        return (system, prompt) -> {
            URI address;
            try {
                address = URI.create(base + "/v1/chat/completions");
                HttpRequest.newBuilder(address);
            } catch (IllegalArgumentException e) {
                throw new IOException("not a web address", e);
            }
            Map<String, Object> body = new java.util.LinkedHashMap<>();
            if (model != null && !model.isBlank()) {
                body.put("model", model);
            }
            body.put("messages", List.of(Map.of("role", "system", "content", system), Map.of("role", "user", "content", prompt)));
            body.put("max_tokens", 300);
            HttpRequest.Builder request = HttpRequest.newBuilder(address).timeout(timeout)
                .header("content-type", "application/json").header("user-agent", "agent-test-blind-spots")
                .POST(HttpRequest.BodyPublishers.ofString(json.writeValueAsString(body)));
            if (key != null && !key.isBlank()) {
                request.header("authorization", "Bearer " + key);
            }
            try {
                HttpResponse<String> answer = http.send(request.build(), HttpResponse.BodyHandlers.ofString());
                JsonNode tree = json.readTree(answer.body());
                if (answer.statusCode() != 200 || tree.path("x_tier").asText().equals("offline")) {
                    throw new IOException("no model available");
                }
                return tree.path("choices").path(0).path("message").path("content").asText();
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                throw new IOException(e);
            }
        };
    }
}
