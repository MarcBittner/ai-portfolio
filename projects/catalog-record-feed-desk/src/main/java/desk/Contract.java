package desk;

import java.util.ArrayList;
import java.util.List;
import java.util.Set;
import tools.jackson.databind.JsonNode;

/** What the search service needs from the cataloging system, and the reading rules that can bridge a change. */
public final class Contract {
    public static final String DATE_ISSUED = "date-from-dateIssued";
    public static final String SUBJECT_TERM = "subject-from-term";
    public static final Set<String> RULES = Set.of(DATE_ISSUED, SUBJECT_TERM);

    public record Entry(String recordId, int revision, String title, String contributor, String issued,
            String format, List<String> subjects, String collection) {}

    public record Verdict(Entry entry, List<String> problems) {
        public boolean ok() {
            return problems.isEmpty();
        }
    }

    private Contract() {}

    public static Verdict read(JsonNode payload, Set<String> rules) {
        List<String> problems = new ArrayList<>();
        String recordId = text(payload, "recordId", problems);
        JsonNode revision = payload.path("revision");
        if (!revision.isIntegralNumber() || revision.asInt() < 1) {
            problems.add("revision: expected a whole number from 1");
        }
        String title = text(payload, "title", problems);
        String contributor = text(payload, "contributor", problems);
        String dateField = rules.contains(DATE_ISSUED) && !payload.has("issued") ? "dateIssued" : "issued";
        String issued = text(payload, dateField, problems);
        if (issued != null && !issued.matches("\\d{4}")) {
            problems.add(dateField + ": expected a four digit year");
        }
        String format = text(payload, "format", problems);
        String collection = text(payload, "collection", problems);
        List<String> subjects = new ArrayList<>();
        JsonNode list = payload.path("subjects");
        if (!list.isArray()) {
            problems.add("subjects: expected a list");
        } else {
            boolean wrongShape = false;
            for (JsonNode item : list) {
                JsonNode value = rules.contains(SUBJECT_TERM) && item.isObject() ? item.path("term") : item;
                if (value.isString()) {
                    subjects.add(value.asString());
                } else {
                    wrongShape = true;
                }
            }
            if (wrongShape) {
                problems.add("subjects: expected text, got an object");
            }
        }
        if (!problems.isEmpty()) {
            return new Verdict(null, problems);
        }
        return new Verdict(new Entry(recordId, revision.asInt(), title, contributor, issued, format, subjects,
                collection), problems);
    }

    private static String text(JsonNode payload, String field, List<String> problems) {
        JsonNode value = payload.path(field);
        if (value.isMissingNode() || value.isNull()) {
            problems.add(field + ": required field is missing");
            return null;
        }
        if (!value.isString() || value.asString().isBlank() || value.asString().length() > 300) {
            problems.add(field + ": expected text of 1 to 300 characters");
            return null;
        }
        return value.asString();
    }
}
