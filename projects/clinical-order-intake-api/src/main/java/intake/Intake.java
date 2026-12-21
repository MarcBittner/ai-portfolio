package intake;

import com.fasterxml.jackson.databind.JsonNode;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import org.springframework.stereotype.Service;

/** Turns a clinician's free-text request into an order draft. The model never sees PHI; code owns every field that is checked. */
@Service
public class Intake {
    private static final Pattern CLIN = Pattern.compile("CL-\\d{4}");
    private static final Pattern DOB = Pattern.compile("\\b(\\d{4}-\\d{2}-\\d{2})\\b");
    private static final Pattern NAME = Pattern.compile("(?:for|patient)\\s+([A-Z][a-z]+(?:\\s+[A-Z][a-z]+){1,2})");
    private static final String SYSTEM = "You read a lab test request with identifiers removed. Reply with JSON only: "
            + "{\"panel\":\"tumor-monitoring|prenatal-screen|transplant-rejection\",\"sampleType\":\"blood-plasma|tissue|urine\"}.";

    private final Llm llm;

    public Intake(Llm llm) {
        this.llm = llm;
    }

    public Map<String, Object> draft(String text, String visitor) {
        Map<String, Object> out = new LinkedHashMap<>();
        out.put("clinicianId", first(CLIN, text, 0));
        out.put("patientName", first(NAME, text, 1));
        out.put("dob", first(DOB, text, 1));
        if (out.get("patientName") != null) Phi.remember((String) out.get("patientName"));
        String masked = Phi.mask(text);
        out.put("promptSentToModel", masked);
        String panel = rulePanel(text), sample = ruleSample(text, panel);
        String source = "fixed rules";
        String tier = "none";
        Llm.Reply r = llm.chat(SYSTEM, masked, visitor, 60);
        if (r != null) {
            JsonNode j = llm.json(r.text());
            String mp = j == null ? null : j.path("panel").asText(null), ms = j == null ? null : j.path("sampleType").asText(null);
            if (mp != null && ms != null && OrderRequest.PANELS.containsKey(mp) && OrderRequest.PANELS.get(mp).contains(ms)) {
                panel = mp;
                sample = ms;
                source = "model, checked by code";
            } else {
                source = "fixed rules (model answer failed the panel/sample check)";
            }
            tier = r.tier() + (r.label().isBlank() ? "" : " · " + r.label());
        }
        out.put("panel", panel);
        out.put("sampleType", sample);
        out.put("panelSource", source);
        out.put("modelTier", tier);
        return out;
    }

    static String rulePanel(String t) {
        String s = t.toLowerCase();
        if (s.contains("pregnan") || s.contains("prenatal") || s.contains("gestation") || s.contains("fetal")) return "prenatal-screen";
        if (s.contains("transplant") || s.contains("graft") || s.contains("rejection")) return "transplant-rejection";
        return "tumor-monitoring";
    }

    static String ruleSample(String t, String panel) {
        String s = t.toLowerCase();
        if (s.contains("urine") && OrderRequest.PANELS.get(panel).contains("urine")) return "urine";
        if (s.contains("tissue") && OrderRequest.PANELS.get(panel).contains("tissue")) return "tissue";
        return "blood-plasma";
    }

    private static String first(Pattern p, String text, int group) {
        Matcher m = p.matcher(text);
        return m.find() ? m.group(group) : null;
    }
}
