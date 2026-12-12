package psw;

import com.fasterxml.jackson.databind.JsonNode;
import java.util.List;

public final class Model {
    private Model() {}

    public record Raw(String source, String tool, String rule, String title, String file, int line, String cwe,
                      String component, String cve, double cvss, boolean exploited, boolean verified, String fix) {}

    public record Waiver(String key, String reason, String owner, String expires) {}

    public record RunIn(JsonNode sarif, JsonNode sbom, JsonNode secrets, List<Waiver> waivers, String asOf) {}

    public record Finding(String id, String key, String title, String severity, double score, String tier,
                          List<String> sources, List<String> tools, String where, String cwe, String cve,
                          String fix, List<String> why, List<String> cra, String waiver, boolean blocking) {}

    public record Suppressed(String cve, String component, String reason) {}

    public record CraRow(String id, String requirement, String status, List<String> findings, String evidence) {}

    public record Counts(int raw, int sast, int sca, int secrets, int deduped, int suppressed) {}

    public record Gate(String verdict, int blockers, int warnings, int waived, List<String> reasons) {}

    public record Report(String asOf, Counts counts, Gate gate, List<Finding> findings, List<Suppressed> suppressed,
                         List<CraRow> cra, String summary) {}
}
