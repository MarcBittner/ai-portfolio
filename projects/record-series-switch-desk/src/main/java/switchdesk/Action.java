package switchdesk;

/** Everything a visitor can do to the sample. One shape, so the browser can send its list again after a restart. */
public record Action(Type type, String series, String id, Integer rev, Change change, Rules rules, Integer stopAfter,
                     Decision decision, String reason, Boolean on) {
    public enum Type { COPY, RULES, HELPFUL_RULES, DECIDE, EDIT, SWITCH, GO_BACK, OLD_SYSTEM }

    public record Outcome(boolean done, String headline, java.util.List<String> steps) {}

    Outcome on(Desk desk) {
        if (type == null) throw new Invalid("The action has no type.");
        return switch (type) {
            case COPY -> copied(desk.copy(series, stopAfter), "");
            case RULES -> {
                if (rules == null) throw new Invalid("The rules are missing.");
                yield copied(desk.changeRules(series, rules, stopAfter), "Rules saved. ");
            }
            case HELPFUL_RULES -> {
                var result = desk.useHelpfulRules(series, stopAfter);
                var outcome = copied(result.copy(), result.rules().isEmpty() ? "No rule change helps here. " : Words.count(result.rules().size(), "rule") + " changed. ");
                var steps = new java.util.ArrayList<>(result.rules().stream().map(o -> o.label() + ": repairs " + o.allFixes() + ", breaks none").toList());
                steps.addAll(outcome.steps());
                yield new Outcome(outcome.done(), outcome.headline(), steps);
            }
            case DECIDE -> {
                desk.decide(series, id, decision, reason);
                yield new Outcome(true, id + ": decision saved with its reason.", java.util.List.of());
            }
            case EDIT -> {
                if (rev == null) throw new Invalid("Look the record up first.");
                desk.edit(series, id, rev, change);
                boolean byNew = desk.answering(series).equals("NEW");
                var waiting = desk.waiting(series).stream().filter(w -> w.id().equals(id)).findFirst();
                yield new Outcome(true, id + " saved in the " + (byNew ? "new" : "old") + " system.",
                    !byNew ? java.util.List.of() : java.util.List.of(waiting.map(w -> "Not yet in the old system: " + w.reason()).orElse("Also written back to the old system")));
            }
            case SWITCH -> moved(desk.switchToNew(series));
            case GO_BACK -> moved(desk.goBack(series));
            case OLD_SYSTEM -> {
                if (on == null) throw new Invalid("Say whether the old system takes edits.");
                desk.series(series);
                desk.oldSystemTakesEdits(on);
                yield new Outcome(true, on ? "The old system takes edits again. Waiting edits were sent." : "The old system no longer takes edits.", java.util.List.of());
            }
        };
    }

    private static Outcome moved(Desk.MoveResult r) {
        return new Outcome(r.done(), r.headline(), r.steps());
    }

    private static Outcome copied(Desk.CopyResult r, String before) {
        if (r.state().equals("STOPPED")) {
            return new Outcome(false, before + "The copy stopped after " + r.stoppedAfter() + " records.",
                java.util.List.of(Words.count(r.read(), "record") + " of this run " + (r.read() == 1 ? "is" : "are") + " saved", "The open batch was undone", "Continue the copy to go on from there"));
        }
        return new Outcome(true, before + "Copy finished: " + Words.count(r.written(), "record") + " written, " + r.unchanged() + " already right.",
            java.util.List.of("Started at " + r.from()));
    }
}
