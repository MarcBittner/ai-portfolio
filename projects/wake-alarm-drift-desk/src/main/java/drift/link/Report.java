package drift.link;

import drift.rule.Held;

/** What a device says about itself. localEdit: its values were changed with its own buttons on top of held.revision. */
public record Report(long seq, Event event, Held held, boolean localEdit) {
    public enum Event { APPLIED, IGNORED_OLD, BUTTON, RECONNECTED }
}
