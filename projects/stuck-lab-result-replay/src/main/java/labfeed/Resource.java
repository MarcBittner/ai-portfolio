package labfeed;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.JsonNode;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.format.DateTimeParseException;
import java.util.Set;

/** The fields of a FHIR R4 Observation or Patient that the pipeline stores. */
public record Resource(String type, String id, Instant lastUpdated, String patient) {
    private static final Set<String> STATUSES = Set.of("preliminary", "final", "amended", "corrected");

    static Resource parse(String json) throws BadRecord {
        JsonNode r;
        try {
            r = Json.MAPPER.readTree(json);
        } catch (JsonProcessingException e) {
            throw new BadRecord("message body", "JSON", "text that does not parse");
        }
        String type = text(r, "resourceType", "resourceType");
        String id = text(r, "id", "id");
        // meta.versionId has no order in FHIR; meta.lastUpdated says which content is newer.
        JsonNode stamp = r.path("meta").path("lastUpdated");
        Instant lastUpdated;
        try {
            lastUpdated = OffsetDateTime.parse(stamp.asText()).toInstant();
        } catch (DateTimeParseException e) {
            throw new BadRecord(type + ".meta.lastUpdated", "a date and time", describe(stamp));
        }
        if (type.equals("Patient")) {
            return new Resource(type, id, lastUpdated, id);
        }
        if (!type.equals("Observation")) {
            throw new BadRecord("resourceType", "Observation or Patient", type);
        }
        if (!STATUSES.contains(r.path("status").asText())) {
            throw new BadRecord("Observation.status", "a result status", describe(r.path("status")));
        }
        text(r.path("code").path("coding").path(0), "code", "Observation.code.coding.code");
        String subject = text(r.path("subject"), "reference", "Observation.subject.reference");
        JsonNode value = r.path("valueQuantity").path("value");
        if (!value.isNumber()) {
            throw new BadRecord("Observation.valueQuantity.value", "a number", describe(value));
        }
        text(r.path("valueQuantity"), "unit", "Observation.valueQuantity.unit");
        return new Resource(type, id, lastUpdated, subject.replaceFirst("^Patient/", ""));
    }

    private static String text(JsonNode node, String name, String path) throws BadRecord {
        JsonNode v = node.path(name);
        if (!v.isTextual() || v.asText().isBlank()) {
            throw new BadRecord(path, "text", describe(v));
        }
        return v.asText();
    }

    private static String describe(JsonNode v) {
        if (v.isMissingNode() || v.isNull()) {
            return "nothing";
        }
        return v.isTextual() ? "the text \"" + v.asText() + "\"" : v.toString();
    }
}
