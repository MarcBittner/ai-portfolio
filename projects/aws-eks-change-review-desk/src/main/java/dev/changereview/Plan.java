package dev.changereview;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.util.ArrayList;
import java.util.List;
import java.util.stream.StreamSupport;

/** Readers for the `terraform show -json` shape. */
final class Plan {
    private Plan() {}

    static List<ObjectNode> resources(JsonNode plan) {
        JsonNode list = plan == null ? null : plan.get("resource_changes");
        if (list == null || !list.isArray() || list.isEmpty()) {
            throw new IllegalArgumentException(
                    "No resource_changes found. Send the output of: terraform show -json tfplan");
        }
        if (list.size() > 500) {
            throw new IllegalArgumentException("Plan has more than 500 resources. Split the change.");
        }
        List<ObjectNode> out = new ArrayList<>();
        for (JsonNode r : list) {
            if (!(r instanceof ObjectNode o) || !o.path("type").isTextual() || !o.path("change").isObject()) {
                throw new IllegalArgumentException("Every resource change needs a type and a change block.");
            }
            out.add(o);
        }
        return out;
    }

    static JsonNode after(ObjectNode r) {
        return r.path("change").path("after");
    }

    static JsonNode before(ObjectNode r) {
        return r.path("change").path("before");
    }

    static boolean removes(ObjectNode r) {
        return StreamSupport.stream(r.path("change").path("actions").spliterator(), false)
                .anyMatch(a -> a.asText().equals("delete"));
    }

    /** Terraform writes single nested blocks as one-element arrays. */
    static JsonNode block(JsonNode node, String name) {
        return node.path(name).path(0);
    }

    static boolean contains(JsonNode array, String value) {
        return StreamSupport.stream(array.spliterator(), false).anyMatch(v -> v.asText().equals(value));
    }
}
