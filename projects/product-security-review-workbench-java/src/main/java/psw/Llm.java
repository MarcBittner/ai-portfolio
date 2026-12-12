package psw;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Set;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import java.util.stream.Collectors;
import psw.Model.Finding;
import psw.Model.Report;

public final class Llm {
    private Llm() {}

    static final ObjectMapper JSON = new ObjectMapper();
    static final HttpClient HTTP = HttpClient.newBuilder().connectTimeout(Duration.ofSeconds(5)).build();
    static final Pattern IDS = Pattern.compile("F-\\d{2}");
    static final Pattern CVES = Pattern.compile("CVE-\\d{4}-\\d{4,7}");

    /** The model may only cite finding ids and CVEs that exist in the report; anything else is rejected. */
    public static String verify(String text, Report r) {
        Set<String> ids = r.findings().stream().map(Finding::id).collect(Collectors.toSet());
        Set<String> cves = r.findings().stream().map(Finding::cve).collect(Collectors.toSet());
        Matcher m = IDS.matcher(text);
        while (m.find()) if (!ids.contains(m.group())) return "cites " + m.group() + ", which is not in the report";
        m = CVES.matcher(text);
        while (m.find()) if (!cves.contains(m.group())) return "cites " + m.group() + ", which is not in the report";
        return null;
    }

    public static Map<String, Object> summarize(Report r, String url) {
        Map<String, Object> out = new LinkedHashMap<>();
        out.put("code_summary", r.summary());
        if (url == null || url.isBlank()) {
            out.put("used", false);
            out.put("note", "LLM_GATEWAY_URL is not set; the code-written summary is the answer.");
            return out;
        }
        String prompt = "Write two sentences for a release manager about this CI security gate result. Cite only the finding ids given.\n"
                + r.summary();
        try {
            String body = JSON.writeValueAsString(Map.of("messages", new Object[]{
                    Map.of("role", "system", "content", "You summarise security gate results. Do not invent findings."),
                    Map.of("role", "user", "content", prompt)}, "max_tokens", 110, "temperature", 0));
            HttpRequest req = HttpRequest.newBuilder(URI.create(url.replaceAll("/+$", "") + "/v1/chat/completions"))
                    .timeout(Duration.ofSeconds(60)).header("content-type", "application/json")
                    .POST(HttpRequest.BodyPublishers.ofString(body)).build();
            long t0 = System.nanoTime();
            HttpResponse<String> resp = HTTP.send(req, HttpResponse.BodyHandlers.ofString());
            if (resp.statusCode() != 200) {
                out.put("used", false);
                out.put("note", resp.statusCode() == 429 ? "gateway rate limit reached, try later" : "gateway HTTP " + resp.statusCode());
                return out;
            }
            JsonNode d = JSON.readTree(resp.body());
            String text = d.path("choices").path(0).path("message").path("content").asText("");
            String tier = d.path("x_tier").asText("unknown");
            out.put("tier", tier);
            out.put("label", d.path("x_label").asText(""));
            out.put("ms", (System.nanoTime() - t0) / 1_000_000);
            if (tier.equals("offline")) {
                out.put("used", false);
                out.put("note", "The gateway answered from its offline tier (no language model); the code-written summary is kept.");
                return out;
            }
            String bad = verify(text, r);
            out.put("text", text);
            out.put("used", bad == null);
            out.put("rejected", bad != null);
            out.put("check", bad == null ? "every cited finding id and CVE exists in the report" : bad);
        } catch (Exception e) {
            out.put("used", false);
            out.put("note", "Model not used: gateway unreachable (" + e.getClass().getSimpleName() + ").");
        }
        return out;
    }
}
