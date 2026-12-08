package gate;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import org.springframework.core.env.Environment;
import org.springframework.stereotype.Component;

/** The shared LLM gateway. Every reply is checked by code before it is shown. */
@Component
public class Model {
    public record Reply(String text, String tier, String label) {}

    private final String url;
    private final ObjectMapper json = new ObjectMapper();
    private final HttpClient http = HttpClient.newBuilder()
            .version(HttpClient.Version.HTTP_1_1).connectTimeout(Duration.ofSeconds(5)).build();

    public Model(Environment env) {
        this.url = env.getProperty("LLM_GATEWAY_URL", "");
    }

    /** Returns null when no real model answered. */
    public Reply ask(String system, String prompt, int maxTokens, String visitor) {
        if (url.isBlank()) {
            return null;
        }
        try {
            String body = json.writeValueAsString(Map.of("max_tokens", maxTokens, "messages", List.of(
                    Map.of("role", "system", "content", system), Map.of("role", "user", "content", prompt))));
            HttpRequest request = HttpRequest.newBuilder(URI.create(url.replaceAll("/+$", "") + "/v1/chat/completions"))
                    .timeout(Duration.ofSeconds(90))
                    .header("content-type", "application/json").header("x-visitor-id", visitor)
                    .POST(HttpRequest.BodyPublishers.ofString(body)).build();
            HttpResponse<String> r = http.send(request, HttpResponse.BodyHandlers.ofString());
            // the gateway answers 429 "retryable" while its CPU model queue is full
            for (int i = 0; i < 2 && r.statusCode() == 429 && r.body().contains("\"retryable\": true"); i++) {
                Thread.sleep(10_000);
                r = http.send(request, HttpResponse.BodyHandlers.ofString());
            }
            if (r.statusCode() != 200) {
                return null;
            }
            JsonNode d = json.readTree(r.body());
            String tier = d.path("x_tier").asText("");
            String text = d.path("choices").path(0).path("message").path("content").asText("").strip();
            if (tier.equals("offline") || text.isEmpty()) {
                return null;
            }
            return new Reply(text, tier, d.path("x_label").asText(tier));
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            return null;
        } catch (Exception e) {
            return null;
        }
    }

    private static final Pattern NUMBER = Pattern.compile("\\d+(?:\\.\\d+)?");

    /** Numbers the model states that do not appear in the facts it was given. */
    public static List<String> inventedNumbers(String reply, String facts) {
        Set<String> known = new HashSet<>();
        Matcher f = NUMBER.matcher(facts);
        while (f.find()) {
            known.add(f.group());
        }
        List<String> out = new ArrayList<>();
        Matcher m = NUMBER.matcher(reply);
        while (m.find()) {
            if (!known.contains(m.group())) {
                out.add(m.group());
            }
        }
        return out;
    }

    public record Proposal(String field, String model, String code, String verdict) {}

    /** Compares the model's reading of a request with the code's. The code's spec is always the one used. */
    public static List<Proposal> compare(String reply, Spec s) {
        List<Proposal> out = new ArrayList<>();
        Map<String, String> code = new java.util.LinkedHashMap<>();
        code.put("service", s.service());
        code.put("environment", s.environment());
        code.put("strategy", s.strategy());
        code.put("approval", s.changeApproval() ? "yes" : "no");
        code.forEach((field, value) -> {
            Matcher m = Pattern.compile("(?im)^\\W*" + field + "\\W*[:=]\\s*([\\w./-]+)").matcher(reply);
            String said = m.find() ? m.group(1).toLowerCase().replaceAll("\\.+$", "") : "";
            String verdict = said.isEmpty() ? "no answer" : said.equals(value) ? "agrees" : "overruled";
            out.add(new Proposal(field, said, value, verdict));
        });
        return out;
    }
}
