package psw;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import psw.Model.CraRow;
import psw.Model.Finding;
import psw.Model.Raw;

/** Maps findings to Annex I of Regulation (EU) 2024/2847 (Cyber Resilience Act). Engineering guidance, not legal advice. */
public final class Cra {
    private Cra() {}

    static final Map<String, String> ANNEX = new LinkedHashMap<>();

    static {
        ANNEX.put("I.2(a)", "No known exploitable vulnerabilities when placed on the market");
        ANNEX.put("I.2(b)", "Secure-by-default configuration, no default credentials");
        ANNEX.put("I.2(d)", "Protection against unauthorised access (authentication, identity management)");
        ANNEX.put("I.2(e)", "Confidentiality of data in transit and at rest (encryption)");
        ANNEX.put("I.2(f)", "Integrity of data, commands, programs and configuration");
        ANNEX.put("I.2(h)", "Availability of essential functions, resilience against denial of service");
        ANNEX.put("I.2(k)", "Reduce incident impact with exploitation mitigation");
        ANNEX.put("I.2(l)", "Security-relevant logging and monitoring");
        ANNEX.put("II.1", "Identify and document components, including a machine-readable SBOM");
        ANNEX.put("II.2", "Address and remediate vulnerabilities without delay");
        ANNEX.put("II.3", "Regular security tests and reviews");
        ANNEX.put("II.7", "Secure distribution of updates");
    }

    static final Map<String, List<String>> BY_CWE = Map.ofEntries(
            Map.entry("CWE-787", List.of("I.2(a)", "I.2(k)")), Map.entry("CWE-125", List.of("I.2(a)", "I.2(k)")),
            Map.entry("CWE-119", List.of("I.2(a)", "I.2(k)")), Map.entry("CWE-416", List.of("I.2(a)", "I.2(k)")),
            Map.entry("CWE-190", List.of("I.2(a)")), Map.entry("CWE-89", List.of("I.2(a)", "I.2(f)")),
            Map.entry("CWE-78", List.of("I.2(a)", "I.2(f)")), Map.entry("CWE-79", List.of("I.2(a)")),
            Map.entry("CWE-798", List.of("I.2(b)", "I.2(d)")), Map.entry("CWE-259", List.of("I.2(b)", "I.2(d)")),
            Map.entry("CWE-287", List.of("I.2(d)")), Map.entry("CWE-306", List.of("I.2(d)")),
            Map.entry("CWE-862", List.of("I.2(d)")), Map.entry("CWE-295", List.of("I.2(e)", "I.2(f)")),
            Map.entry("CWE-327", List.of("I.2(e)")), Map.entry("CWE-319", List.of("I.2(e)")),
            Map.entry("CWE-311", List.of("I.2(e)")), Map.entry("CWE-345", List.of("I.2(f)", "II.7")),
            Map.entry("CWE-494", List.of("I.2(f)", "II.7")), Map.entry("CWE-502", List.of("I.2(f)", "I.2(a)")),
            Map.entry("CWE-400", List.of("I.2(h)")), Map.entry("CWE-770", List.of("I.2(h)")),
            Map.entry("CWE-532", List.of("I.2(l)", "I.2(e)")), Map.entry("CWE-778", List.of("I.2(l)")));

    static List<String> map(Raw head, Set<String> sources, String cwe) {
        List<String> out = new ArrayList<>();
        if (sources.contains("sca")) {
            out.add("I.2(a)");
            out.add("II.2");
        }
        for (String c : BY_CWE.getOrDefault(cwe, List.of())) if (!out.contains(c)) out.add(c);
        if (out.isEmpty()) out.add("I.2(a)");
        return out;
    }

    static List<CraRow> coverage(List<Finding> fs, boolean sbom, boolean sast, boolean secrets) {
        List<CraRow> rows = new ArrayList<>();
        for (var e : ANNEX.entrySet()) {
            List<String> hits = fs.stream().filter(f -> f.cra().contains(e.getKey())).map(Finding::id).toList();
            boolean open = fs.stream().anyMatch(f -> f.cra().contains(e.getKey()) && !f.waiver().contains("waived until"));
            String status;
            String evidence;
            switch (e.getKey()) {
                case "II.1" -> {
                    status = sbom ? "evidenced" : "gap";
                    evidence = sbom ? "CycloneDX SBOM ingested" : "no SBOM in this run";
                }
                case "II.3" -> {
                    status = sast ? "evidenced" : "gap";
                    evidence = sast ? "SAST report ingested" + (secrets ? " with a secrets scan" : "") : "no SAST report in this run";
                }
                default -> {
                    status = hits.isEmpty() ? "no findings" : open ? "open" : "waived";
                    evidence = hits.isEmpty() ? "nothing mapped in this run; absence of findings is not proof of conformity"
                            : hits.size() + " finding(s)";
                }
            }
            rows.add(new CraRow(e.getKey(), e.getValue(), status, hits, evidence));
        }
        return rows;
    }
}
