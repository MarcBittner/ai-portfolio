package dev.changereview;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.util.Map;

/** Rough monthly price from a fixed table. Good for comparing two versions of a change, not for billing. */
final class Cost {
    private Cost() {}

    private static final Map<String, Integer> INSTANCE = Map.of(
            "m6i.large", 70, "m6i.xlarge", 140, "m6i.2xlarge", 280, "r6i.xlarge", 184,
            "db.r6g.large", 164, "db.r6g.xlarge", 329);

    static double monthlyDelta(Change change) {
        double delta = 0;
        for (ObjectNode r : change.resources()) {
            String type = r.path("type").asText();
            delta += price(type, Plan.after(r)) - price(type, Plan.before(r));
        }
        return Math.round(delta);
    }

    private static double price(String type, JsonNode state) {
        if (!state.isObject()) {
            return 0;
        }
        return switch (type) {
            case "aws_eks_cluster" -> 73;
            case "aws_nat_gateway" -> 33;
            case "aws_eks_node_group" -> INSTANCE.getOrDefault(state.path("instance_types").path(0).asText(), 0)
                    * Plan.block(state, "scaling_config").path("desired_size").asInt()
                    * (state.path("capacity_type").asText().equals("SPOT") ? 0.35 : 1);
            case "aws_db_instance" -> INSTANCE.getOrDefault(state.path("instance_class").asText(), 0)
                    * (state.path("multi_az").asBoolean() ? 2 : 1);
            case "aws_ebs_volume" -> state.path("size").asInt()
                    * (state.path("type").asText().equals("gp3") ? 0.08 : 0.10);
            default -> 0;
        };
    }
}
