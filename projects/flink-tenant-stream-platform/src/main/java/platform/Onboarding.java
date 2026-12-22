package platform;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/** Guardrails a team's request must pass before the platform renders its Terraform. */
public final class Onboarding {
    static final int SLOT_QUOTA = 8;

    public record Request(String name, int parallelism, int checkpointSec, int recoverySec, int freshnessSec,
            boolean keyedState, int stateTtlHours) {}

    public static Map<String, Object> review(Request r) {
        if (r.name() == null || !r.name().matches("[a-z][a-z0-9-]{2,30}")) {
            throw new IllegalArgumentException("name: 3 to 31 lowercase letters, digits or dashes");
        }
        Map<String, Object> out = new LinkedHashMap<>();
        List<String> blockers = new ArrayList<>();
        if (!r.keyedState() && r.freshnessSec() >= 900) {
            out.put("verdict", "not Flink");
            out.put("findings", List.of("No state across events and 15 minutes of staleness is acceptable: load to the warehouse and run a scheduled query."));
            out.put("terraform", "");
            return out;
        }
        if (r.parallelism() < 1 || r.parallelism() > SLOT_QUOTA) {
            blockers.add("parallelism " + r.parallelism() + " is outside the tenant quota of 1 to " + SLOT_QUOTA + " slots");
        }
        if (r.checkpointSec() < 10) {
            blockers.add("checkpoint interval under 10 s spends the job on snapshots");
        }
        if (r.checkpointSec() > r.recoverySec()) {
            blockers.add("checkpoint interval " + r.checkpointSec() + " s is longer than the " + r.recoverySec() + " s recovery target");
        }
        if (r.keyedState() && r.stateTtlHours() < 1) {
            blockers.add("keyed state without a TTL grows without bound");
        }
        out.put("verdict", blockers.isEmpty() ? "approved" : "blocked");
        out.put("findings", blockers);
        out.put("terraform", blockers.isEmpty() ? terraform(r) : "");
        return out;
    }

    static String terraform(Request r) {
        return """
                module "%s" {
                  source = "./modules/flink-tenant"

                  tenant                 = "%s"
                  parallelism            = %d
                  checkpoint_interval_ms = %d
                  freshness_slo_seconds  = %d
                  state_ttl_hours        = %d
                  code_bucket_arn        = var.code_bucket_arn
                  code_key               = "jobs/%s.jar"
                  alert_topic_arn        = var.alert_topic_arn
                }
                """.formatted(r.name(), r.name(), r.parallelism(), r.checkpointSec() * 1000, r.freshnessSec(),
                r.stateTtlHours(), r.name());
    }
}
