package gate;

import java.util.ArrayList;
import java.util.List;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

public record Spec(String service, String environment, String branch, String strategy, int coverageMin,
                   boolean sonar, boolean checkmarx, boolean changeApproval, List<String> notes) {

    public static final List<String> ENVIRONMENTS = List.of("dev", "staging", "prod");
    public static final List<String> STRATEGIES = List.of("canary", "linear", "all-at-once");

    private static final Pattern SERVICE = Pattern.compile("\\b([a-z][a-z0-9]*(?:-[a-z0-9]+)*-(?:service|api|svc|worker))\\b");
    private static final Pattern BRANCH = Pattern.compile("(?:\\bbranch\\s*[:=]?\\s*['\"]?|\\bfrom (?:the )?)((?:main|master|develop|release/[\\w.-]+))");
    private static final Pattern COVERAGE = Pattern.compile("(?:coverage\\D{0,24}?(\\d{2,3})\\s*(?:%|percent)?)|(?:(\\d{2,3})\\s*(?:%|percent)\\s*(?:test )?coverage)");

    /** Reads a plain-English request or a Jenkinsfile. Deterministic; the model never decides these fields. */
    public static Spec parse(String text) {
        String raw = text == null ? "" : text;
        // comment lines are untrusted prose, not pipeline settings
        String t = raw.lines().filter(l -> !l.strip().startsWith("//") && !l.strip().startsWith("#"))
                .reduce("", (a, b) -> a + b + "\n").toLowerCase();
        boolean jenkins = t.contains("pipeline {") || t.contains("stage(");

        String service = first(SERVICE, t, "app-service");
        String environment = t.matches("(?s).*\\b(prod|production)\\b.*") ? "prod"
                : t.matches("(?s).*\\b(staging|stage env|uat)\\b.*") ? "staging" : "dev";
        String branch = first(BRANCH, t, "main");
        String strategy = t.matches("(?s).*\\b(all.at.once|straight to|big.bang|in.place)\\b.*") ? "all-at-once"
                : t.matches("(?s).*\\blinear\\b.*") ? "linear" : "canary";
        int coverage = 80;
        Matcher m = COVERAGE.matcher(t);
        if (m.find()) {
            coverage = Math.min(100, Integer.parseInt(m.group(1) != null ? m.group(1) : m.group(2)));
        }
        boolean sonar = !t.matches("(?s).*\\b(skip|no|without)\\s+(the\\s+)?sonar.*");
        boolean checkmarx = !t.matches("(?s).*\\b(skip|no|without)\\s+(the\\s+)?(checkmarx|security scan|sast).*");
        boolean approval = !t.matches("(?s).*\\b(skip|no|without)\\s+(the\\s+)?(approval|change ticket|change request|cab).*")
                && (!jenkins || t.contains("input ") || t.contains("servicenow"));

        List<String> notes = new ArrayList<>();
        if (jenkins) {
            notes.add("Read as a Jenkinsfile: stages map to CodeBuild and CodeDeploy actions.");
        }
        if (environment.equals("prod")) {
            if (!sonar) { sonar = true; notes.add("Policy: production cannot skip the SonarQube quality gate. Added back."); }
            if (!checkmarx) { checkmarx = true; notes.add("Policy: production cannot skip the Checkmarx scan. Added back."); }
            if (!approval) { approval = true; notes.add("Policy: production needs an approved ServiceNow change. Added."); }
            if (strategy.equals("all-at-once")) { strategy = "canary"; notes.add("Policy: production ships blue/green with a canary, never all at once."); }
            if (coverage < 80) { coverage = 80; notes.add("Policy: production coverage floor is 80%."); }
        }
        return new Spec(service, environment, branch, strategy, coverage, sonar, checkmarx, approval, List.copyOf(notes));
    }

    private static String first(Pattern p, String t, String fallback) {
        Matcher m = p.matcher(t);
        return m.find() ? m.group(1) : fallback;
    }
}
