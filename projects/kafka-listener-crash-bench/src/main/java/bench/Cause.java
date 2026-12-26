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
        boolean threw = kinds(o).contains("error");
        return switch (group) {
            case "again" -> REPEATED;
            case "crash" -> {
                if (wrong.stream().anyMatch(w -> w.contains("random id"))) {
                    yield "The first try had sent its message before the consumer died. The retry makes a new id and sends another one.";
                }
                if (!transactional) {
                    yield "Without a transaction each statement is saved at once. After the crash the retry does not know what is done and what is missing.";
                }
                yield unsent ? "The database had committed when the consumer died. The retry sees finished work and skips what was still to do."
                        : "The database had committed when the consumer died, but Kafka was not told. The message comes again and is handled again.";
            }
            case "broker" -> {
                if (!unsent) {
                    yield "The work before the failed send was already saved, and the retry does it again.";
                }
                yield threw ? "The work before the failed send was already saved. The retry takes the message for handled and does not send."
                        : "send() does not throw when the broker is away. It returns a future with the error. Nobody looked at it, or the error was caught "
                                + "and not passed on, so the listener ends well and the message is gone.";
            }
            case "database" -> "The statements before the lost connection were saved, or the error was caught and not passed on.";
            case "pair" -> bothReadFirst(o) ? "Both consumers read the old value before either writes. The second write replaces the first one."
                    : "The two consumers change the same data in turns, and the listener does not expect that.";
            case "twin" -> {
                int second = first(o, 2, "deliver");
                if (second > first(o, 1, "ack")) {
                    yield REPEATED;
                }
                yield kinds(o).contains("read") ? "The second consumer looks before the first has noted that the message was handled, so both do the work."
                        : "Both consumers do the same work side by side, and nothing stops the second one.";
            }
            default -> "";
        };
    }

    private static final String REPEATED = "Nothing in the listener notices that it has handled this message before.";

    private static List<String> kinds(Outcome o) {
        return o.steps().stream().map(Delivery.Step::kind).toList();
    }

    /** The place of the first step of this kind, or behind the last step. */
    private static int first(Outcome o, int consumer, String kind) {
        for (int i = 0; i < o.steps().size(); i++) {
            if (o.steps().get(i).consumer() == consumer && o.steps().get(i).kind().equals(kind)) {
                return i;
            }
        }
        return o.steps().size();
    }

    private static boolean bothReadFirst(Outcome o) {
        return first(o, 1, "read") < first(o, 2, "write") && first(o, 2, "read") < first(o, 1, "write");
    }
}
