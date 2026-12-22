package dev.fanout;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.io.InputStream;
import java.io.UncheckedIOException;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

/** Runs the Task and Succeed subset of Amazon States Language, with Retry and Catch. */
public class StateMachine {
    public interface Tasks {
        void run(String resource) throws TaskError;
    }

    public record Step(String state, String status, int attempt, long waitedSeconds, String detail) {}

    public record Execution(boolean succeeded, String endState, List<Step> steps, long seconds, String error) {}

    private final JsonNode definition;

    public StateMachine(JsonNode definition) {
        this.definition = definition;
    }

    public static StateMachine load(String classpathResource) {
        try (InputStream in = StateMachine.class.getResourceAsStream(classpathResource)) {
            return new StateMachine(new ObjectMapper().readTree(in));
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
    }

    public List<String> states() {
        List<String> names = new ArrayList<>();
        definition.get("States").fieldNames().forEachRemaining(names::add);
        return names;
    }

    public Execution run(Tasks tasks) {
        List<Step> steps = new ArrayList<>();
        String current = definition.get("StartAt").asText();
        long clock = 0;
        for (int hops = 0; hops < 50; hops++) {
            JsonNode state = definition.get("States").get(current);
            if (state.get("Type").asText().equals("Succeed")) {
                steps.add(new Step(current, "succeeded", 1, 0, ""));
                return new Execution(true, current, steps, clock, null);
            }
            int attempt = 1;
            long waited = 0;
            while (true) {
                try {
                    tasks.run(state.get("Resource").asText());
                    steps.add(new Step(current, "succeeded", attempt, waited, ""));
                    current = state.get("Next").asText();
                    break;
                } catch (TaskError e) {
                    JsonNode retry = match(state.get("Retry"), e.name());
                    if (retry != null && attempt <= retry.path("MaxAttempts").asInt(3)) {
                        steps.add(new Step(current, "retrying", attempt, waited, e.name() + ": " + e.getMessage()));
                        waited = Math.round(retry.path("IntervalSeconds").asInt(1)
                                * Math.pow(retry.path("BackoffRate").asDouble(2.0), attempt - 1));
                        clock += waited;
                        attempt++;
                        continue;
                    }
                    JsonNode caught = match(state.get("Catch"), e.name());
                    steps.add(new Step(current, caught != null ? "caught" : "failed", attempt, waited,
                            e.name() + ": " + e.getMessage()));
                    if (caught == null) {
                        return new Execution(false, current, steps, clock, e.name());
                    }
                    current = caught.get("Next").asText();
                    break;
                }
            }
        }
        throw new IllegalStateException("state machine did not finish");
    }

    private static JsonNode match(JsonNode rules, String error) {
        if (rules == null) {
            return null;
        }
        for (JsonNode rule : rules) {
            for (JsonNode name : rule.get("ErrorEquals")) {
                if (name.asText().equals(error) || name.asText().equals("States.ALL")) {
                    return rule;
                }
            }
        }
        return null;
    }

    public Map<String, Object> describe() {
        return Map.of("states", states(), "definition", definition);
    }
}
