package psw;

import java.time.LocalDate;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import psw.Model.Counts;
import psw.Model.CraRow;
import psw.Model.Finding;
import psw.Model.Gate;
import psw.Model.Raw;
import psw.Model.Report;
import psw.Model.RunIn;
import psw.Model.Suppressed;
import psw.Model.Waiver;

public final class Triage {
    private Triage() {}

    static final List<String> EXPOSED = List.of("src/net/", "src/update/", "mgmt/");
    static final List<String> TEST_PATHS = List.of("tests/", "test/", "fixtures/");
    static final double BLOCK_AT = 9.0;
    static final double WARN_AT = 7.0;

    static final class Group {
        final List<Raw> items = new ArrayList<>();
        String key;
    }

    static String keyOf(Raw r) {
        return r.source().equals("sca") ? "sca|" + r.component() + "|" + r.cve() : "loc|" + r.file() + "|" + r.cwe();
    }

    static List<Group> dedupe(List<Raw> raws) {
        Map<String, List<Group>> byKey = new LinkedHashMap<>();
        List<Group> all = new ArrayList<>();
        for (Raw r : raws) {
            String k = keyOf(r);
            Group hit = null;
            for (Group g : byKey.computeIfAbsent(k, x -> new ArrayList<>())) {
                Raw head = g.items.get(0);
                if (r.source().equals("sca") || Math.abs(head.line() - r.line()) <= 2) {
                    hit = g;
                    break;
                }
            }
            if (hit == null) {
                hit = new Group();
                hit.key = k + (r.source().equals("sca") ? "" : ":" + r.line());
                byKey.get(k).add(hit);
                all.add(hit);
            }
            hit.items.add(r);
        }
        return all;
    }

    static String severity(double score) {
        return score >= 9 ? "critical" : score >= 7 ? "high" : score >= 4 ? "medium" : "low";
    }

    static String tier(double score) {
        return score >= BLOCK_AT ? "P0" : score >= WARN_AT ? "P1" : score >= 4 ? "P2" : "P3";
    }

    public static Report run(RunIn in) {
        LocalDate asOf = in.asOf() == null || in.asOf().isBlank() ? LocalDate.now() : LocalDate.parse(in.asOf());
        List<Raw> sast = Ingest.sarif(in.sarif());
        Ingest.Sca sca = Ingest.sbom(in.sbom());
        List<Raw> secrets = Ingest.secrets(in.secrets());
        List<Raw> all = new ArrayList<>(sast);
        all.addAll(sca.findings());
        all.addAll(secrets);

        Map<String, Waiver> waivers = new LinkedHashMap<>();
        if (in.waivers() != null) for (Waiver w : in.waivers()) waivers.put(w.key(), w);

        List<Finding> scored = new ArrayList<>();
        for (Group g : dedupe(all)) scored.add(score(g, waivers, asOf));
        scored.sort(Comparator.comparingDouble(Finding::score).reversed().thenComparing(Finding::key));
        List<Finding> numbered = new ArrayList<>();
        for (int i = 0; i < scored.size(); i++) {
            Finding f = scored.get(i);
            numbered.add(new Finding(String.format("F-%02d", i + 1), f.key(), f.title(), f.severity(), f.score(),
                    f.tier(), f.sources(), f.tools(), f.where(), f.cwe(), f.cve(), f.fix(), f.why(), f.cra(),
                    f.waiver(), f.blocking()));
        }

        boolean sbomPresent = sca.components() > 0;
        Gate gate = gate(numbered, sbomPresent, !sast.isEmpty());
        List<CraRow> cra = Cra.coverage(numbered, sbomPresent, !sast.isEmpty(), !secrets.isEmpty());
        Counts counts = new Counts(all.size(), sast.size(), sca.findings().size(), secrets.size(), numbered.size(),
                sca.suppressed().size());
        Report r = new Report(asOf.toString(), counts, gate, numbered, sca.suppressed(), cra, "");
        return new Report(r.asOf(), r.counts(), r.gate(), r.findings(), r.suppressed(), r.cra(), summary(r));
    }

    static Finding score(Group g, Map<String, Waiver> waivers, LocalDate asOf) {
        Raw head = g.items.get(0);
        List<String> why = new ArrayList<>();
        double base = 0;
        boolean exploited = false;
        boolean verified = false;
        Set<String> sources = new LinkedHashSet<>();
        Set<String> tools = new LinkedHashSet<>();
        for (Raw r : g.items) {
            if (r.cvss() > base) base = r.cvss();
            exploited |= r.exploited();
            verified |= r.verified();
            sources.add(r.source());
            tools.add(r.tool());
            if (r.title().length() > head.title().length() && head.source().equals("sca")) head = r;
        }
        Raw best = g.items.stream().max(Comparator.comparingDouble(Raw::cvss)).orElse(head);
        double s = base;
        why.add("base " + fmt(base) + " from " + best.tool());
        if (exploited) { s += 2; why.add("+2.0 known exploited (CISA KEV)"); }
        if (verified) { s += 1.5; why.add("+1.5 secret verified live"); }
        if (g.items.size() > 1) {
            double bump = Math.min(1.0, 0.5 * (g.items.size() - 1));
            s += bump;
            why.add("+" + fmt(bump) + " corroborated by " + g.items.size() + " reports (" + String.join(", ", tools) + ")");
        }
        String path = head.file();
        if (EXPOSED.stream().anyMatch(path::startsWith)) { s += 1; why.add("+1.0 on an externally reachable path"); }
        if (TEST_PATHS.stream().anyMatch(path::contains)) { s -= 3; why.add("-3.0 under a test or fixture path"); }
        s = Math.max(0, Math.min(10, Math.round(s * 10) / 10.0));

        String where = head.source().equals("sca") ? head.component() : head.file() + ":" + head.line();
        String title = best.title();
        String fix = g.items.stream().map(Raw::fix).filter(x -> !x.isBlank()).findFirst().orElse("");
        List<String> cra = Cra.map(g.items.get(0), sources, best.cwe());
        Waiver w = waivers.get(g.key);
        String waiverNote = "";
        boolean waived = false;
        if (w != null) {
            boolean live = LocalDate.parse(w.expires()).isAfter(asOf) || LocalDate.parse(w.expires()).isEqual(asOf);
            waived = live;
            waiverNote = (live ? "waived until " : "waiver EXPIRED on ") + w.expires() + " (" + w.owner() + "): " + w.reason();
        }
        boolean block = s >= BLOCK_AT || exploited || verified;
        return new Finding("", g.key, title, severity(s), s, tier(s), new ArrayList<>(sources), new ArrayList<>(tools),
                where, best.cwe().isEmpty() ? head.cwe() : best.cwe(), head.cve(), fix, why, cra, waiverNote,
                block && !waived);
    }

    static Gate gate(List<Finding> fs, boolean sbom, boolean sast) {
        int blockers = 0;
        int warnings = 0;
        int waived = 0;
        List<String> reasons = new ArrayList<>();
        for (Finding f : fs) {
            if (f.blocking()) {
                blockers++;
                reasons.add(f.id() + " blocks: " + f.title());
            } else if (f.waiver().contains("waived until")) {
                waived++;
            } else if (f.score() >= WARN_AT) {
                warnings++;
            }
        }
        if (!sbom) { blockers++; reasons.add("no SBOM supplied (CRA Annex I Part II(1) requires one)"); }
        if (!sast) reasons.add("no SAST report supplied; verdict covers only what was ingested");
        String verdict = blockers > 0 ? "FAIL" : warnings > 0 ? "WARN" : "PASS";
        return new Gate(verdict, blockers, warnings, waived, reasons);
    }

    static String fmt(double d) {
        return String.format("%.1f", d);
    }

    static String summary(Report r) {
        Gate g = r.gate();
        StringBuilder sb = new StringBuilder();
        sb.append("Gate ").append(g.verdict()).append(": ").append(r.counts().raw()).append(" raw findings became ")
                .append(r.counts().deduped()).append(" after dedupe");
        if (r.counts().suppressed() > 0) sb.append(" (").append(r.counts().suppressed()).append(" more suppressed by VEX)");
        sb.append("; ").append(g.blockers()).append(" blocking, ").append(g.warnings()).append(" to fix this sprint, ")
                .append(g.waived()).append(" under an active waiver.");
        List<Finding> top = r.findings().stream().filter(Finding::blocking).limit(3).toList();
        for (Finding f : top) sb.append(' ').append(f.id()).append(' ').append(f.where()).append(" (").append(f.score()).append(").");
        return sb.toString();
    }
}
