package dev.changereview;

import com.fasterxml.jackson.databind.node.ObjectNode;
import java.util.function.BiPredicate;
import java.util.function.Consumer;

/** One architecture standard. A null fix means a person has to redesign the change. */
public record Standard(
        String id,
        String area,
        Severity severity,
        String title,
        String postMortem,
        String fixText,
        BiPredicate<Change, ObjectNode> broken,
        Consumer<ObjectNode> fix) {

    public enum Severity { BLOCK, CHANGE, NOTE }
}
