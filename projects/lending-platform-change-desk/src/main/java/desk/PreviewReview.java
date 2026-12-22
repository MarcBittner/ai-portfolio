package desk;

import com.fasterxml.jackson.databind.JsonNode;
import java.util.ArrayList;
import java.util.List;
import java.util.Set;

/** Release gate over the JSON that {@code pulumi preview --json} prints. */
public final class PreviewReview {
    public record Finding(String severity, String resource, String problem, String fix) {}

    public record Result(boolean blocked, String verdict, int changes, List<Finding> findings) {}

    private static final Set<String> HOLDS_DATA =
            Set.of("gcp:sql/databaseInstance:DatabaseInstance", "gcp:storage/bucket:Bucket");

    public static Result review(JsonNode preview) {
        if (preview == null || !preview.path("steps").isArray()) {
            throw new IllegalArgumentException("Expected the JSON from pulumi preview --json, with a \"steps\" list.");
        }
        List<Finding> out = new ArrayList<>();
        int changes = 0;
        for (JsonNode step : preview.path("steps")) {
            String op = step.path("op").asText();
            if (op.equals("same")) continue;
            changes++;
            String urn = step.path("urn").asText();
            String[] parts = urn.split("::");
            String name = parts[parts.length - 1];
            JsonNode state = step.has("newState") ? step.path("newState") : step.path("oldState");
            String type = state.path("type").asText(parts.length > 1 ? parts[parts.length - 2] : "");
            JsonNode in = state.path("inputs");

            if (HOLDS_DATA.contains(type) && (op.contains("replace") || op.equals("delete"))) {
                out.add(new Finding("BLOCK", name, "This change would " + (op.equals("delete") ? "delete" : "replace")
                        + " a resource that holds lender data.", "Change it in place, or plan a migration and a restore test."));
            }
            if (op.equals("delete") || op.equals("delete-replaced")) continue;
            switch (type) {
                case "gcp:compute/firewall:Firewall" -> {
                    if (contains(in.path("sourceRanges"), "0.0.0.0/0")) {
                        out.add(new Finding("BLOCK", name, "The firewall rule is open to the whole internet.",
                                "List the source ranges that need it, or use Identity-Aware Proxy."));
                    }
                }
                case "gcp:sql/databaseInstance:DatabaseInstance" -> {
                    if (!in.path("deletionProtection").asBoolean(false)) {
                        out.add(new Finding("BLOCK", name, "Deletion protection is off on the database.",
                                "Set deletionProtection: true."));
                    }
                    if (in.path("settings").path("ipConfiguration").path("ipv4Enabled").asBoolean(false)) {
                        out.add(new Finding("WARN", name, "The database gets a public IP address.",
                                "Use private IP and set ipv4Enabled: false."));
                    }
                }
                case "gcp:storage/bucket:Bucket" -> {
                    if (!in.path("publicAccessPrevention").asText().equals("enforced")) {
                        out.add(new Finding("WARN", name, "The bucket does not prevent public access.",
                                "Set publicAccessPrevention: \"enforced\"."));
                    }
                }
                case "gcp:storage/bucketIAMMember:BucketIAMMember", "gcp:cloudrunv2/serviceIamMember:ServiceIamMember" -> {
                    if (in.path("member").asText().startsWith("all")) {
                        out.add(new Finding("BLOCK", name, "Access is granted to " + in.path("member").asText() + ".",
                                "Grant a named service account or group."));
                    }
                }
                default -> { }
            }
        }
        connections(preview, out);
        boolean blocked = out.stream().anyMatch(f -> f.severity().equals("BLOCK"));
        String verdict = blocked ? "BLOCKED: do not apply" : out.isEmpty() ? "SAFE TO APPLY" : "APPLY AFTER REVIEW";
        return new Result(blocked, verdict, changes, out);
    }

    /** Unchanged resources count too: raising instances can break a database the change never touches. */
    private static void connections(JsonNode preview, List<Finding> out) {
        int maxConnections = 0;
        for (JsonNode step : preview.path("steps")) {
            for (JsonNode flag : step.path("newState").path("inputs").path("settings").path("databaseFlags")) {
                if (flag.path("name").asText().equals("max_connections")) maxConnections = flag.path("value").asInt();
            }
        }
        if (maxConnections == 0) return;
        for (JsonNode step : preview.path("steps")) {
            JsonNode template = step.path("newState").path("inputs").path("template");
            int instances = template.path("scaling").path("maxInstanceCount").asInt();
            for (JsonNode env : template.path("containers").path(0).path("envs")) {
                int pool = env.path("name").asText().equals("DB_POOL_SIZE") ? env.path("value").asInt() : 0;
                if (instances * pool > ConnectionBudget.usable(maxConnections)) {
                    String[] parts = step.path("urn").asText().split("::");
                    out.add(new Finding("BLOCK", parts[parts.length - 1], instances + " instances x pool " + pool + " = "
                            + instances * pool + " database connections, " + ConnectionBudget.usable(maxConnections)
                            + " are free.", "Set DB_POOL_SIZE to "
                            + ConnectionBudget.safePoolSize(instances, maxConnections) + " or lower."));
                }
            }
        }
    }

    private static boolean contains(JsonNode array, String value) {
        for (JsonNode n : array) {
            if (n.asText().equals(value)) return true;
        }
        return false;
    }

    private PreviewReview() {}
}
