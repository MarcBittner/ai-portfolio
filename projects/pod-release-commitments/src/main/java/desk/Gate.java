package desk;

import java.util.*;

/** What stops a change from shipping. A person, never an agent, has to stand behind each one. */
final class Gate {
    record Change(String id, String title, String writtenBy, String owner, List<String> reviewers,
                  boolean testsPass, String sensitiveArea, String ungrantedTool) {
        int reviewersNeeded() {
            return sensitiveArea == null ? 1 : 2;
        }
    }

    static List<String> holds(Change c) {
        List<String> holds = new ArrayList<>();
        if (!c.testsPass()) holds.add("Tests are failing");
        if (c.ungrantedTool() != null) holds.add("The agent used access it was not given: " + c.ungrantedTool());
        int missing = c.reviewersNeeded() - c.reviewers().size();
        if (missing > 0) {
            holds.add(c.sensitiveArea() == null
                    ? "No person has reviewed it"
                    : c.sensitiveArea() + " needs two reviewers, " + missing + " missing");
        }
        return holds;
    }

    static Optional<Refusal> refuse(Change c, String reviewer) {
        if (reviewer.equals(c.owner())) {
            return Optional.of(new Refusal(422, reviewer + ("agent".equals(c.writtenBy())
                    ? " ran the agent that wrote this change, so someone else has to review it."
                    : " wrote this change, so someone else has to review it.")));
        }
        if (c.reviewers().contains(reviewer)) return Optional.of(new Refusal(409, reviewer + " already reviewed this change."));
        if (!c.testsPass()) return Optional.of(new Refusal(409, "Tests are failing. Fix them before anyone signs off."));
        if (c.ungrantedTool() != null) {
            return Optional.of(new Refusal(409, "A sign-off cannot clear this. The agent's work has to be redone with the right access."));
        }
        if (c.reviewers().size() >= c.reviewersNeeded()) return Optional.of(new Refusal(409, "This change has all the reviews it needs."));
        return Optional.empty();
    }

    record Refusal(int status, String message) {}
}
