package outagereview;

import java.util.ArrayList;
import java.util.List;
import java.util.Optional;

/** The resources on the path of a reading, found by following the event source mapping. */
final class Terraform {
    final Hcl hcl;
    final Hcl.Block mapping;
    final Hcl.Block queue;
    final Hcl.Block function;
    final Hcl.Block database;
    final Optional<Hcl.Block> throttle;
    final Optional<Hcl.Attr> redrive;
    final Optional<Hcl.Block> dlq;
    final Optional<Hcl.Attr> maxConnections;

    Terraform(String text) {
        hcl = new Hcl(text);
        mapping = only("aws_lambda_event_source_mapping");
        queue = follow(mapping, "event_source_arn", "aws_sqs_queue");
        function = follow(mapping, "function_name", "aws_lambda_function");
        database = only("aws_db_instance");
        throttle = throttle();
        Optional<Hcl.Attr> separate = hcl.resources("aws_sqs_queue_redrive_policy").stream()
                .filter(b -> b.attrs().containsKey("queue_url")
                        && hcl.referenced(b.attrs().get("queue_url"), "aws_sqs_queue").filter(queue::equals).isPresent())
                .map(b -> b.attrs().get("redrive_policy")).filter(a -> a != null).findFirst();
        redrive = Optional.ofNullable(queue.attrs().get("redrive_policy")).or(() -> separate);
        dlq = redrive.flatMap(a -> hcl.referenced(a, "aws_sqs_queue"));
        maxConnections = Optional.ofNullable(database.attrs().get("parameter_group_name"))
                .flatMap(a -> hcl.referenced(a, "aws_db_parameter_group"))
                .flatMap(g -> g.blocks().stream()
                        .filter(p -> p.type().equals("parameter") && p.attrs().containsKey("name") && p.attrs().containsKey("value"))
                        .filter(p -> hcl.string(p.attrs().get("name")).equals("max_connections"))
                        .map(p -> p.attrs().get("value")).findFirst());
    }

    /** The limits every device meets. With several candidates the review would have to guess, so it asks. */
    private Optional<Hcl.Block> throttle() {
        for (String type : List.of("aws_api_gateway_stage", "aws_api_gateway_method_settings", "aws_api_gateway_rest_api")) {
            hcl.resources(type).stream().findFirst().ifPresent(b -> {
                throw hcl.unreadable(b.start(), type + " belongs to a REST API. This review reads the limits of an HTTP API: aws_apigatewayv2_stage.");
            });
        }
        List<Hcl.Block> limits = new ArrayList<>();
        for (Hcl.Block stage : hcl.resources("aws_apigatewayv2_stage")) {
            for (Hcl.Block b : stage.blocks()) {
                if (b.type().equals("route_settings") && b.attrs().keySet().stream().anyMatch(a -> a.startsWith("throttling_"))) {
                    throw hcl.unreadable(b.start(), "This route has its own limits. Put the limits of the readings route into default_route_settings.");
                }
                if (b.type().equals("default_route_settings")) limits.add(b);
            }
        }
        if (limits.size() > 1) throw hcl.unreadable(limits.get(1).start(), "Two gateway stages have limits. Keep the one the devices send to.");
        return limits.stream().findFirst();
    }

    /** A proxy counts only when one of its targets is the database of the readings. */
    boolean proxy() {
        return hcl.resources("aws_db_proxy_target").stream().map(b -> b.attrs().get("db_instance_identifier")).filter(a -> a != null)
                .anyMatch(a -> hcl.referenced(a, "aws_db_instance").filter(database::equals).isPresent()
                        || Optional.ofNullable(database.attrs().get("identifier")).filter(id -> hcl.resolved(id).equals(hcl.resolved(a))).isPresent());
    }

    private Hcl.Block only(String type) {
        List<Hcl.Block> found = hcl.resources(type);
        if (found.size() == 1) return found.get(0);
        throw hcl.unreadable(found.size() > 1 ? found.get(1).start() : 0, found.isEmpty()
                ? "No resource \"" + type + "\" was found. Modules are not followed: paste the resources themselves."
                : "There are " + found.size() + " resources of type " + type + ". Keep the one that stores readings.");
    }

    private Hcl.Block follow(Hcl.Block from, String attr, String type) {
        Hcl.Attr a = from.attrs().get(attr);
        if (a == null) throw hcl.unreadable(from.start(), "The event source mapping has no " + attr + ".");
        return hcl.referenced(a, type)
                .orElseThrow(() -> hcl.unreadable(a.start(), attr + " = " + a.expr() + " does not lead to a " + type + " in this file."));
    }
}
