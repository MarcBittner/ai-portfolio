package gate;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.UUID;
import org.springframework.stereotype.Service;

/** Runs a release: gates first, then a change that a person must approve, then a blue/green shift watched by an alarm. */
@Service
public class Pipeline {
    public record Step(String stage, String status, String detail) {}

    public record Shift(int minute, int greenPercent, double errorPercent) {}

    public static final class Run {
        public String id;
        public String scenario;
        public String commit;
        public Spec spec;
        public String status = "running";
        public String changeNumber;
        public String changeSysId;
        public String reason;
        public final List<Step> steps = new ArrayList<>();
        public final List<Shift> traffic = new ArrayList<>();
        public final List<Clients.Call> calls = Clients.log();
    }

    public record Scan(double coverage, int sonarBugs, int checkmarxHigh, double canaryErrorPercent) {}

    public static final Map<String, Scan> SCENARIOS = new LinkedHashMap<>();
    static {
        SCENARIOS.put("healthy", new Scan(86.4, 0, 0, 0.2));
        SCENARIOS.put("coverage-drop", new Scan(61.5, 0, 0, 0.2));
        SCENARIOS.put("security-finding", new Scan(87.2, 0, 2, 0.2));
        SCENARIOS.put("bad-canary", new Scan(88.1, 0, 0, 4.7));
    }
    public static final double ERROR_LIMIT_PERCENT = 1.0;

    private final Clients clients;
    private final Map<String, Run> runs = java.util.Collections.synchronizedMap(new LinkedHashMap<String, Run>() {
        @Override
        protected boolean removeEldestEntry(Map.Entry<String, Run> e) {
            return size() > 200;
        }
    });

    public Pipeline(Clients clients) {
        this.clients = clients;
    }

    public Run get(String id) {
        return runs.get(id);
    }

    public Run start(Spec spec, String scenario) {
        Scan scan = SCENARIOS.get(scenario);
        if (scan == null) {
            throw new IllegalArgumentException("unknown scenario");
        }
        Run r = new Run();
        r.id = UUID.randomUUID().toString();
        r.scenario = scenario;
        r.spec = spec;
        r.commit = r.id.replace("-", "").substring(0, 12);
        runs.put(r.id, r);

        clients.buildStatus(r.calls, repo(r), r.commit, "INPROGRESS", "pipeline started");
        r.steps.add(new Step("Source", "passed", "Bitbucket " + spec.branch() + " at " + r.commit));
        r.steps.add(new Step("Build", "passed", "CodeBuild compiled and tested"));
        if (spec.sonar()) {
            boolean ok = scan.coverage() >= spec.coverageMin() && scan.sonarBugs() == 0;
            String detail = String.format(Locale.ROOT, "coverage %.1f%% against a floor of %d%%, %d new bugs",
                    scan.coverage(), spec.coverageMin(), scan.sonarBugs());
            r.steps.add(new Step("SonarQube", ok ? "passed" : "failed", detail));
            if (!ok) {
                return stop(r, "SonarQube quality gate failed: " + detail);
            }
        }
        if (spec.checkmarx()) {
            boolean ok = scan.checkmarxHigh() == 0;
            String detail = scan.checkmarxHigh() + " high-severity findings (limit 0)";
            r.steps.add(new Step("Checkmarx", ok ? "passed" : "failed", detail));
            if (!ok) {
                return stop(r, "Checkmarx scan failed: " + detail);
            }
        }
        if (spec.changeApproval()) {
            Map<String, Object> change = clients.createChange(r.calls, Map.of(
                    "short_description", "Deploy " + spec.service() + " " + r.commit + " to " + spec.environment(),
                    "type", "normal",
                    "risk", spec.environment().equals("prod") ? "moderate" : "low",
                    "implementation_plan", "CodeDeploy blue/green, " + spec.strategy(),
                    "backout_plan", "Automatic rollback to the blue task set on alarm",
                    "test_plan", "CodeBuild tests, SonarQube gate, Checkmarx scan"));
            r.changeNumber = String.valueOf(change.get("number"));
            r.changeSysId = String.valueOf(change.get("sys_id"));
            r.status = "awaiting-approval";
            r.steps.add(new Step("ChangeApproval", "waiting", r.changeNumber + " waits for a decision in ServiceNow"));
            return r;
        }
        return deploy(r);
    }

    public synchronized Run decide(Run r, boolean approve) {
        if (!"awaiting-approval".equals(r.status)) {
            throw new IllegalStateException("run is " + r.status + ", not awaiting approval");
        }
        r.steps.removeLast();
        if (!approve) {
            clients.updateChange(r.calls, r.changeSysId, Map.of("approval", "rejected", "state", "4"));
            r.steps.add(new Step("ChangeApproval", "failed", r.changeNumber + " rejected; PutApprovalResult=Rejected"));
            return stop(r, "Change " + r.changeNumber + " was rejected");
        }
        clients.updateChange(r.calls, r.changeSysId, Map.of("approval", "approved", "state", "-1"));
        r.steps.add(new Step("ChangeApproval", "passed", r.changeNumber + " approved; PutApprovalResult=Approved"));
        return deploy(r);
    }

    private Run deploy(Run r) {
        Scan scan = SCENARIOS.get(r.scenario);
        int[][] plan = switch (r.spec.strategy()) {
            case "linear" -> new int[][] {{0, 10}, {1, 20}, {2, 30}, {4, 50}, {7, 80}, {9, 100}};
            case "all-at-once" -> new int[][] {{0, 100}};
            default -> new int[][] {{0, 10}, {5, 100}};
        };
        for (int[] p : plan) {
            r.traffic.add(new Shift(p[0], p[1], scan.canaryErrorPercent()));
            if (scan.canaryErrorPercent() > ERROR_LIMIT_PERCENT) {
                r.traffic.add(new Shift(p[0] + 2, 0, 0.2));
                String detail = String.format(Locale.ROOT, "alarm: %.1f%% errors on green at %d%% traffic (limit %.1f%%); rolled back to blue",
                        scan.canaryErrorPercent(), p[1], ERROR_LIMIT_PERCENT);
                r.steps.add(new Step("BlueGreen", "failed", detail));
                if (r.changeSysId != null) {
                    clients.updateChange(r.calls, r.changeSysId,
                            Map.of("state", "3", "close_code", "unsuccessful", "close_notes", detail));
                }
                return stop(r, detail);
            }
        }
        r.steps.add(new Step("BlueGreen", "passed", "green task set takes 100% of traffic"));
        if (r.changeSysId != null) {
            clients.updateChange(r.calls, r.changeSysId,
                    Map.of("state", "3", "close_code", "successful", "close_notes", "Deployed " + r.commit));
        }
        r.status = "succeeded";
        clients.buildStatus(r.calls, repo(r), r.commit, "SUCCESSFUL", "released to " + r.spec.environment());
        return r;
    }

    private Run stop(Run r, String reason) {
        r.status = "failed";
        r.reason = reason;
        clients.buildStatus(r.calls, repo(r), r.commit, "FAILED", reason);
        return r;
    }

    private static String repo(Run r) {
        return "acme/" + r.spec.service();
    }
}
