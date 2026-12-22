package dev.changereview;

import com.fasterxml.jackson.databind.node.ObjectNode;
import java.util.ArrayList;
import java.util.List;

/** A proposed infrastructure change: where it lands, and the resource_changes of its Terraform plan. */
public record Change(String id, String title, String author, String account, String region, int tier,
        List<ObjectNode> resources) {

    boolean production() {
        return account.startsWith("prod");
    }

    boolean tierOne() {
        return production() && tier == 1;
    }

    boolean declares(String type) {
        return resources.stream().anyMatch(r -> r.path("type").asText().equals(type) && !Plan.removes(r));
    }

    Change copy() {
        List<ObjectNode> copies = new ArrayList<>();
        resources.forEach(r -> copies.add(r.deepCopy()));
        return new Change(id, title, author, account, region, tier, copies);
    }
}
