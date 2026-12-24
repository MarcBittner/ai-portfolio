package drift.web;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import drift.rule.Desired;
import drift.rule.Held;
import drift.rule.RepairPlan;
import drift.rule.Routine;
import drift.rule.Situation;
import drift.rule.Verdict;
import drift.rule.Words;
import org.springframework.stereotype.Component;

import java.time.DateTimeException;
import java.time.DayOfWeek;
import java.time.Instant;
import java.time.LocalTime;
import java.time.ZoneId;
import java.util.ArrayList;
import java.util.EnumSet;
import java.util.List;
import java.util.Set;

/** Judges device state documents a visitor pastes: {"state": {"desired": ..., "reported": ...}}. Nothing is stored. */
@Component
public class StateCheck {
    static final int MOST = 200;

    public static class BadInput extends RuntimeException {
        BadInput(String message) {
            super(message);
        }
    }

    public record Checked(String device, Verdict.Kind verdict, String outcome, String why, RepairPlan.Action action, Desired message,
                          String after, List<String> notes) {
    }

    private final ObjectMapper json;

    public StateCheck(ObjectMapper json) {
        this.json = json;
    }

    public List<Checked> check(String text, Instant deskNow) {
        JsonNode root;
        try {
            root = json.readTree(text);
        } catch (JsonProcessingException e) {
            var at = e.getLocation();
            throw new BadInput("This is not valid JSON" + (at == null ? "." : ", see line " + at.getLineNr() + ", column " + at.getColumnNr() + "."));
        }
        if (root == null || !root.isContainerNode() || root.isEmpty()) {
            throw new BadInput("Paste one device state, or a list of them.");
        }
        if (!root.isArray()) {
            return List.of(one(root, "", deskNow));
        }
        if (root.size() > MOST) {
            throw new BadInput("At most " + MOST + " devices at a time. This list has " + root.size() + ".");
        }
        List<Checked> out = new ArrayList<>();
        for (int i = 0; i < root.size(); i++) {
            out.add(one(root.get(i), "[" + i + "].", deskNow));
        }
        return out;
    }

    private static Checked one(JsonNode doc, String path, Instant deskNow) {
        Instant now = doc.hasNonNull("now") ? parse(path + "now", () -> Instant.parse(doc.get("now").asText()), "a UTC time such as 2027-11-06T13:45:00Z") : deskNow;
        if (now.isBefore(Instant.parse("2000-01-01T00:00:00Z")) || now.isAfter(Instant.parse("2100-01-01T00:00:00Z"))) {
            throw new BadInput(path + "now must be between the years 2000 and 2100.");
        }
        String d = path + "state.desired";
        String r = path + "state.reported";
        JsonNode desired = object(doc.at("/state/desired"), d);
        JsonNode reported = object(doc.at("/state/reported"), r);
        Routine saved = new Routine(wake(desired, d), days(desired, d), bool(desired, d, "enabled"), zone(desired, d));
        boolean fixed = reported.hasNonNull("utcOffsetMinutes");
        if (fixed == reported.hasNonNull("zone")) {
            throw new BadInput(r + " needs either utcOffsetMinutes or zone, not both and not neither.");
        }
        Held held = new Held(revision(reported, r), wake(reported, r), days(reported, r), bool(reported, r, "enabled"),
                fixed ? offset(reported, r) : null, fixed ? null : zone(reported, r));
        boolean online = !doc.has("connected") || bool(doc, path + "document", "connected");
        Situation s = new Situation(saved, revision(desired, d), held, held.revision(), online, now, false);
        RepairPlan plan = RepairPlan.of(s);
        String name = doc.path("device").asText("");
        return new Checked(name.length() > 60 ? name.substring(0, 60) : name, plan.before().kind(), Words.outcome(plan.before(), saved.zone()),
                Words.why(s, plan, null), plan.action(), plan.message(), plan.after() == null ? null : Words.outcome(plan.after(), saved.zone()), plan.notes());
    }

    private static JsonNode object(JsonNode n, String path) {
        if (!n.isObject()) {
            throw new BadInput(path + " is missing.");
        }
        return n;
    }

    private static LocalTime wake(JsonNode n, String path) {
        return parse(path + ".wakeTime", () -> {
            String text = n.path("wakeTime").asText();
            if (!text.matches("\\d\\d:\\d\\d")) {
                throw new DateTimeException("format");
            }
            return LocalTime.parse(text);
        }, "a time such as 06:30");
    }

    private static Set<DayOfWeek> days(JsonNode n, String path) {
        JsonNode list = n.path("days");
        Set<DayOfWeek> days = EnumSet.noneOf(DayOfWeek.class);
        if (!list.isArray()) {
            throw new BadInput(path + ".days must be a list such as [\"MON\", \"TUE\"].");
        }
        for (JsonNode day : list) {
            String text = day.asText().toUpperCase(java.util.Locale.ROOT);
            days.add(EnumSet.allOf(DayOfWeek.class).stream().filter(x -> x.name().equals(text) || x.name().substring(0, 3).equals(text)).findFirst()
                    .orElseThrow(() -> new BadInput(path + ".days has an unknown day: " + (text.length() > 20 ? text.substring(0, 20) : text) + ".")));
        }
        return days;
    }

    private static boolean bool(JsonNode n, String path, String field) {
        if (!n.path(field).isBoolean()) {
            throw new BadInput(path + "." + field + " must be true or false.");
        }
        return n.get(field).booleanValue();
    }

    private static long revision(JsonNode n, String path) {
        JsonNode v = n.path("revision");
        if (!v.canConvertToLong() || !v.isIntegralNumber() || v.longValue() < 0) {
            throw new BadInput(path + ".revision must be a whole number.");
        }
        return v.longValue();
    }

    private static int offset(JsonNode n, String path) {
        JsonNode v = n.get("utcOffsetMinutes");
        if (!v.isInt() || Math.abs(v.intValue()) > 14 * 60) {
            throw new BadInput(path + ".utcOffsetMinutes must be a whole number between -840 and 840.");
        }
        return v.intValue();
    }

    private static ZoneId zone(JsonNode n, String path) {
        return parse(path + ".zone", () -> region(n.path("zone").asText()), "a zone such as America/Denver");
    }

    static ZoneId region(String name) {
        if (!ZoneId.getAvailableZoneIds().contains(name)) {
            throw new DateTimeException("unknown zone");
        }
        return ZoneId.of(name);
    }

    private static <T> T parse(String path, java.util.function.Supplier<T> parser, String expected) {
        try {
            return parser.get();
        } catch (DateTimeException e) {
            throw new BadInput(path + " must be " + expected + ".");
        }
    }
}
