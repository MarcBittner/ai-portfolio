package psw;

import com.fasterxml.jackson.databind.JsonNode;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import psw.Model.Raw;
import psw.Model.Suppressed;

public final class Ingest {
    private Ingest() {}

    private static final Pattern CWE = Pattern.compile("(?i)cwe[-_/ ]?(\\d{1,4})");

    public record Sca(List<Raw> findings, List<Suppressed> suppressed, int components) {}

    static String cweOf(String text) {
        if (text == null) return "";
        Matcher m = CWE.matcher(text);
        return m.find() ? "CWE-" + m.group(1) : "";
    }

    public static List<Raw> sarif(JsonNode doc) {
        List<Raw> out = new ArrayList<>();
        if (doc == null || doc.isMissingNode() || doc.isNull()) return out;
        JsonNode runs = doc.path("runs");
        if (!runs.isArray()) throw new IllegalArgumentException("SARIF: 'runs' must be an array");
        for (JsonNode run : runs) {
            String tool = run.path("tool").path("driver").path("name").asText("sast");
            Map<String, JsonNode> rules = new HashMap<>();
            for (JsonNode r : run.path("tool").path("driver").path("rules")) rules.put(r.path("id").asText(), r);
            for (JsonNode res : run.path("results")) {
                String id = res.path("ruleId").asText("unknown");
                JsonNode rule = rules.getOrDefault(id, res);
                String cwe = cweOf(res.path("properties").path("cwe").asText(""));
                if (cwe.isEmpty()) for (JsonNode t : rule.path("properties").path("tags")) {
                    cwe = cweOf(t.asText());
                    if (!cwe.isEmpty()) break;
                }
                if (cwe.isEmpty()) cwe = cweOf(id);
                double score = rule.path("properties").path("security-severity").asDouble(
                        res.path("properties").path("security-severity").asDouble(-1));
                if (score < 0) score = switch (res.path("level").asText("warning")) {
                    case "error" -> 7.5;
                    case "note" -> 2.5;
                    default -> 5.0;
                };
                JsonNode loc = res.path("locations").path(0).path("physicalLocation");
                String file = loc.path("artifactLocation").path("uri").asText("unknown");
                int line = loc.path("region").path("startLine").asInt(0);
                String title = res.path("message").path("text").asText(rule.path("shortDescription").path("text").asText(id));
                out.add(new Raw("sast", tool, id, title, file, line, cwe, "", "", score, false, false, ""));
            }
        }
        return out;
    }

    public static Sca sbom(JsonNode doc) {
        List<Raw> out = new ArrayList<>();
        List<Suppressed> gone = new ArrayList<>();
        if (doc == null || doc.isMissingNode() || doc.isNull()) return new Sca(out, gone, 0);
        if (!"CycloneDX".equals(doc.path("bomFormat").asText())) {
            throw new IllegalArgumentException("SBOM: bomFormat must be CycloneDX");
        }
        Map<String, JsonNode> comps = new HashMap<>();
        for (JsonNode c : doc.path("components")) comps.put(c.path("bom-ref").asText(c.path("name").asText()), c);
        for (JsonNode v : doc.path("vulnerabilities")) {
            String cve = v.path("id").asText();
            double cvss = 0;
            for (JsonNode r : v.path("ratings")) cvss = Math.max(cvss, r.path("score").asDouble(0));
            boolean kev = false;
            for (JsonNode p : v.path("properties")) {
                if ("cisa-kev".equals(p.path("name").asText()) && "true".equals(p.path("value").asText())) kev = true;
            }
            String state = v.path("analysis").path("state").asText("");
            String cwe = v.path("cwes").isArray() && v.path("cwes").size() > 0 ? "CWE-" + v.path("cwes").get(0).asText() : "";
            for (JsonNode a : v.path("affects")) {
                JsonNode c = comps.get(a.path("ref").asText());
                String name = c == null ? a.path("ref").asText() : c.path("name").asText() + " " + c.path("version").asText();
                if (state.equals("not_affected") || state.equals("false_positive")) {
                    gone.add(new Suppressed(cve, name, "VEX " + state + ": " + v.path("analysis").path("detail").asText("")));
                    continue;
                }
                out.add(new Raw("sca", "cyclonedx", cve, v.path("description").asText(cve), "", 0, cwe, name, cve,
                        cvss, kev, false, v.path("recommendation").asText("")));
            }
        }
        return new Sca(out, gone, doc.path("components").size());
    }

    public static List<Raw> secrets(JsonNode doc) {
        List<Raw> out = new ArrayList<>();
        if (doc == null || doc.isMissingNode() || doc.isNull()) return out;
        if (!doc.isArray()) throw new IllegalArgumentException("secrets report must be a JSON array");
        for (JsonNode s : doc) {
            boolean verified = s.path("Verified").asBoolean(false);
            String rule = s.path("RuleID").asText("secret");
            out.add(new Raw("secrets", s.path("Tool").asText("gitleaks"), rule,
                    s.path("Description").asText("Secret in source"), s.path("File").asText("unknown"),
                    s.path("StartLine").asInt(0), "CWE-798", "", "", verified ? 9.0 : 6.5, false, verified,
                    "Rotate the credential, remove it from history, load it from the secret store"));
        }
        return out;
    }
}
