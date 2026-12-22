package dev.changereview;

import static dev.changereview.Plan.after;
import static dev.changereview.Plan.before;
import static dev.changereview.Plan.block;
import static dev.changereview.Plan.contains;
import static dev.changereview.Plan.removes;
import static dev.changereview.Standard.Severity.BLOCK;
import static dev.changereview.Standard.Severity.CHANGE;
import static dev.changereview.Standard.Severity.NOTE;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.util.List;
import java.util.Set;
import java.util.function.BiPredicate;
import java.util.function.Consumer;

public final class Standards {
    private Standards() {}

    private static final Set<String> DATABASES = Set.of("aws_db_instance", "aws_rds_cluster");
    private static final Set<String> STATEFUL =
            Set.of("aws_db_instance", "aws_rds_cluster", "aws_dynamodb_table", "aws_s3_bucket", "aws_ebs_volume");

    public static final List<Standard> ALL = List.of(
            standard("EKS-01", "Security", BLOCK, "EKS API endpoint is open to the whole internet",
                    "PM-07: a leaked kubeconfig was usable from outside the network for six hours.",
                    "Set endpoint_public_access = false and reach the API over the Transit Gateway.",
                    on("aws_eks_cluster", a -> block(a, "vpc_config").path("endpoint_public_access").asBoolean()
                            && contains(block(a, "vpc_config").path("public_access_cidrs"), "0.0.0.0/0")),
                    a -> {
                        ObjectNode vpc = (ObjectNode) a.path("vpc_config").path(0);
                        vpc.put("endpoint_public_access", false);
                        vpc.putArray("public_access_cidrs");
                    }),
            standard("EKS-02", "Observability", CHANGE, "Control plane audit logs are off",
                    "PM-11: nobody could say who deleted a namespace. The audit log did not exist.",
                    "Add api, audit and authenticator to enabled_cluster_log_types.",
                    on("aws_eks_cluster", a -> !contains(a.path("enabled_cluster_log_types"), "audit")),
                    a -> {
                        ArrayNode logs = a.putArray("enabled_cluster_log_types");
                        List.of("api", "audit", "authenticator").forEach(logs::add);
                    }),
            standard("EKS-03", "Zero downtime", BLOCK, "Cluster upgrade skips a Kubernetes minor version",
                    "PM-15: a two-version jump removed an API that the ingress controller still called.",
                    "Upgrade one minor version per change and check removed APIs between each.",
                    (c, r) -> r.path("type").asText().equals("aws_eks_cluster")
                            && minor(before(r)) > 0 && minor(after(r)) - minor(before(r)) > 1,
                    null),
            standard("EKS-04", "Resilience", CHANGE, "Node group does not span three availability zones",
                    "PM-03: one zone failed and every replica of checkout was in it.",
                    "Give the node group one private subnet in each of three zones.",
                    (c, r) -> c.production() && is(r, "aws_eks_node_group") && after(r).path("subnet_ids").size() < 3,
                    a -> {
                        ArrayNode subnets = a.putArray("subnet_ids");
                        List.of("subnet-private-a", "subnet-private-b", "subnet-private-c").forEach(subnets::add);
                    }),
            standard("EKS-05", "Zero downtime", CHANGE, "Node rollout may replace too many nodes at once",
                    "PM-09: a node image update drained half the fleet and requests timed out.",
                    "Set update_config { max_unavailable_percentage = 25 }.",
                    (c, r) -> {
                        JsonNode update = block(after(r), "update_config");
                        return c.production() && is(r, "aws_eks_node_group")
                                && (update.isMissingNode()
                                        || update.path("max_unavailable_percentage").asInt(0) > 33);
                    },
                    a -> a.putArray("update_config").addObject().put("max_unavailable_percentage", 25)),
            standard("DATA-01", "Resilience", BLOCK, "Production database runs in a single zone",
                    "PM-02: a zone event took the order database down for 3 hours.",
                    "Set multi_az = true.",
                    (c, r) -> c.production() && DATABASES.contains(type(r)) && !after(r).path("multi_az").asBoolean(),
                    a -> a.put("multi_az", true)),
            standard("DATA-02", "Resilience", BLOCK, "Database can be deleted, or has under 7 days of backups",
                    "PM-05: a cleanup script deleted a database whose newest backup was a day old.",
                    "Set deletion_protection = true and backup_retention_period = 14.",
                    (c, r) -> c.production() && DATABASES.contains(type(r))
                            && (!after(r).path("deletion_protection").asBoolean()
                                    || after(r).path("backup_retention_period").asInt(0) < 7),
                    a -> a.put("deletion_protection", true).put("backup_retention_period", 14)),
            standard("DATA-03", "Zero downtime", BLOCK, "The plan destroys or replaces a data store",
                    "PM-01: a renamed identifier replaced a table. The restore took 9 hours.",
                    "Create the new store beside the old one, copy, switch reads, then remove the old one.",
                    (c, r) -> c.production() && removes(r) && STATEFUL.contains(type(r)),
                    null),
            standard("DR-01", "Disaster recovery", BLOCK, "Tier 1 table has no copy in a second region",
                    "PM-12: a regional fault left sign-in with nothing to fail over to.",
                    "Pick a recovery region that satisfies data residency, then add a replica block for it.",
                    (c, r) -> c.tierOne() && is(r, "aws_dynamodb_table") && after(r).path("replica").isEmpty(),
                    null),
            standard("DR-02", "Disaster recovery", CHANGE, "Point-in-time recovery is off",
                    "PM-13: a bad deploy corrupted rows and the last export was 20 hours old.",
                    "Set point_in_time_recovery { enabled = true }.",
                    (c, r) -> c.production() && is(r, "aws_dynamodb_table")
                            && !block(after(r), "point_in_time_recovery").path("enabled").asBoolean(),
                    a -> a.putArray("point_in_time_recovery").addObject().put("enabled", true)),
            standard("NET-01", "Security", BLOCK, "Admin or database port is open to the internet",
                    "PM-06: port 5432 was reachable for two weeks after a late-night debug session.",
                    "Allow only the VPC range 10.0.0.0/8.",
                    (c, r) -> is(r, "aws_security_group") && openPort(after(r)),
                    a -> a.path("ingress").forEach(rule -> {
                        if (world(rule)) {
                            ((ObjectNode) rule).putArray("cidr_blocks").add("10.0.0.0/8");
                        }
                    })),
            standard("IAM-01", "Security", BLOCK, "IAM policy allows every action on every resource",
                    "PM-08: a build role with full access was used to create mining instances.",
                    "List the actions the workload calls and the resources it owns.",
                    (c, r) -> is(r, "aws_iam_policy") && wildcard(after(r).path("policy").asText()),
                    null),
            standard("OBS-01", "Observability", CHANGE, "Tier 1 service ships with no alarm",
                    "PM-10: customers reported the outage 25 minutes before anyone was paged.",
                    "Add an aws_cloudwatch_metric_alarm in the same change as the service.",
                    (c, r) -> c.tierOne() && (DATABASES.contains(type(r)) || is(r, "aws_dynamodb_table")) && !c.declares("aws_cloudwatch_metric_alarm"),
                    null),
            standard("FIN-01", "FinOps", NOTE, "gp2 volume costs more than gp3",
                    "Quarterly cost review: gp3 is about 20% cheaper per GB with a higher baseline.",
                    "Set type = \"gp3\".",
                    on("aws_ebs_volume", a -> a.path("type").asText().equals("gp2")),
                    a -> a.put("type", "gp3")),
            standard("FIN-02", "FinOps", NOTE, "Non-production nodes are paid at on-demand price",
                    "Quarterly cost review: staging was a third of the node bill.",
                    "Set capacity_type = \"SPOT\".",
                    (c, r) -> !c.production() && is(r, "aws_eks_node_group")
                            && !after(r).path("capacity_type").asText().equals("SPOT"),
                    a -> a.put("capacity_type", "SPOT")));

    private static Standard standard(String id, String area, Standard.Severity severity, String title,
            String postMortem, String fixText, BiPredicate<Change, ObjectNode> broken, Consumer<ObjectNode> fix) {
        return new Standard(id, area, severity, title, postMortem, fixText, broken, fix);
    }

    private static BiPredicate<Change, ObjectNode> on(String type, java.util.function.Predicate<JsonNode> test) {
        return (c, r) -> is(r, type) && test.test(after(r));
    }

    private static String type(ObjectNode r) {
        return r.path("type").asText();
    }

    /** A resource that is being deleted has no "after" state to check. */
    private static boolean is(ObjectNode r, String type) {
        return type(r).equals(type) && after(r).isObject();
    }

    private static int minor(JsonNode cluster) {
        String[] parts = cluster.path("version").asText("").split("\\.");
        return parts.length == 2 && parts[1].matches("\\d{1,3}") ? Integer.parseInt(parts[1]) : 0;
    }

    private static boolean world(JsonNode rule) {
        return contains(rule.path("cidr_blocks"), "0.0.0.0/0");
    }

    private static boolean openPort(JsonNode group) {
        for (JsonNode rule : group.path("ingress")) {
            int from = rule.path("from_port").asInt();
            boolean web = from == rule.path("to_port").asInt() && (from == 80 || from == 443);
            if (world(rule) && !web) {
                return true;
            }
        }
        return false;
    }

    private static boolean wildcard(String policy) {
        try {
            JsonNode statements = Json.MAPPER.readTree(policy).path("Statement");
            for (JsonNode s : statements.isArray() ? statements : List.of(statements)) {
                if (s.path("Effect").asText().equals("Allow") && star(s.path("Action")) && star(s.path("Resource"))) {
                    return true;
                }
            }
            return false;
        } catch (com.fasterxml.jackson.core.JsonProcessingException e) {
            return false;
        }
    }

    private static boolean star(JsonNode value) {
        return value.asText().equals("*") || contains(value, "*");
    }
}
