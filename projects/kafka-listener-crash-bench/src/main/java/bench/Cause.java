package bench;

import bench.Delivery.Outcome;
import java.util.List;

/** Says why a story ended wrong. Rules on what happened in the run, no model. */
class Cause {
    static String of(String group, Outcome o, List<String> wrong) {
        boolean unsent = wrong.stream().anyMatch(w -> w.startsWith("Never sent"));
        boolean rolledBack = o.steps().stream().anyMatch(s -> s.kind().equals("rollback"));
        boolean transactional = rolledBack || o.steps().stream().anyMatch(s -> s.kind().equals("commit"));
        if (o.committedChecked()) {
            return "The exception is a checked one. @Transactional commits on checked exceptions, so the database keeps the change and marks the "
                    + "message as handled. The retry then finds nothing to do, and the outgoing message is lost.";
        }
        if (o.parked()) {
            return "The listener fails on each try, so the message is set aside. The state it left behind makes the retry fail too.";
        }
        return switch (group) {
            case "again" -> "Nothing in the listener notices that it has handled this message before.";
            case "crash" -> transactional
                    ? "The database had committed when the consumer died. The retry sees finished work and skips what was still to do."
                    : "Without a transaction each statement is saved at once. The crash leaves half of the work, and the retry does not know which half.";
            case "broker" -> unsent
                    ? "send() does not throw when the broker is away. It returns a future, and nobody looked at it. The listener ends well and the message is gone."
                    : "The work before the failed send was already saved, and the retry does it again.";
            case "database" -> "The statements before the lost connection were saved, or the error was caught and not passed on.";
            case "pair" -> "Both consumers read the old value before either writes. The second write replaces the first one.";
            case "twin" -> "Both consumers look before either has written, so both think the message is new.";
            default -> "";
        };
    }
}
