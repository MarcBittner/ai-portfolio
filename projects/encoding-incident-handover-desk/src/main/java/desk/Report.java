package desk;

import java.util.ArrayList;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeSet;

public final class Report {
    public record Learning(String code, String cause, int incidents, int accounts, int score, String ticketTitle,
                           String module, String acceptance) {}

    private Report() {}

    public static String handover(List<Incident> all) {
        StringBuilder sb = new StringBuilder("# US shift handover to Europe\n\n");
        List<Triage.Decision> esc = new ArrayList<>(), wait = new ArrayList<>(), done = new ArrayList<>();
        Map<String, Incident> byId = new LinkedHashMap<>();
        for (Incident i : all) byId.put(i.id(), i);
        for (Incident i : all) {
            Triage.Decision d = Triage.decide(i, all);
            if (i.status().equals("resolved")) done.add(d);
            else if (i.status().equals("waiting-customer")) wait.add(d);
            else if (d.action().equals("ESCALATE")) esc.add(d);
            else wait.add(d);
        }
        esc.sort(Comparator.comparing(Triage.Decision::severity));
        sb.append("## Needs a Europe engineer first thing (").append(esc.size()).append(")\n");
        for (Triage.Decision d : esc) sb.append("- ").append(d.euNote()).append(" Check back in ").append(d.nextCheckMinutes()).append(" min.\n");
        sb.append("\n## Handled on the US side, waiting on the customer or a re-check (").append(wait.size()).append(")\n");
        for (Triage.Decision d : wait) sb.append("- ").append(d.euNote()).append(" Re-check in ").append(d.nextCheckMinutes()).append(" min.\n");
        sb.append("\n## Closed this shift (").append(done.size()).append(")\n");
        for (Triage.Decision d : done) sb.append("- ").append(d.incidentId()).append(" ").append(byId.get(d.incidentId()).account()).append(": ").append(d.cause()).append("\n");
        sb.append("\nRule used: anything product-side, or customer-side with viewers hit for 30+ minutes, goes to Europe; everything else is resolved here.\n");
        return sb.toString();
    }

    public static List<Learning> learnings(List<Incident> all) {
        Map<String, List<Incident>> byCode = new LinkedHashMap<>();
        for (Incident i : all) byCode.computeIfAbsent(i.code(), k -> new ArrayList<>()).add(i);
        List<Learning> out = new ArrayList<>();
        for (Map.Entry<String, List<Incident>> e : byCode.entrySet()) {
            List<Incident> list = e.getValue();
            TreeSet<String> accounts = new TreeSet<>();
            int score = 0;
            for (Incident i : list) {
                accounts.add(i.account());
                score += i.weight() * (i.viewerImpact() ? 2 : 1);
            }
            Triage.Rule r = Triage.RULES.get(e.getKey());
            String cause = r == null ? "Unclassified" : r.cause();
            String title = switch (r == null ? Triage.Side.UNKNOWN : r.side()) {
                case PRODUCT -> "Fix: " + cause;
                case CUSTOMER_CONFIG, CUSTOMER_INPUT -> "Validate at job creation: " + cause;
                case CAPACITY -> "Surface in the dashboard: " + cause;
                default -> "Add to the known-cause table: " + e.getKey();
            };
            String module = r == null ? "support-tooling" : r.module();
            String acceptance = "A job reproducing " + e.getKey() + " is rejected or handled with a clear message, and the regression is covered by a test in " + module + ".";
            out.add(new Learning(e.getKey(), cause, list.size(), accounts.size(), score, title, module, acceptance));
        }
        out.sort(Comparator.comparingInt(Learning::score).reversed());
        return out;
    }
}
