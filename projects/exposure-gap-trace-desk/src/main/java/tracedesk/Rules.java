package tracedesk;

import java.util.Map;

/** How the interface treats a message. TODAY is the code that runs now. */
record Rules(Count count, Id id, Day day, Order order, Map<String, String> sites) {
    enum Count { TAKE, REFUSE }

    enum Id { NUMBER, BIRTH, TEXT }

    enum Day { UTC, WIDE, LOCAL }

    enum Order { ARRIVAL, VERSION }

    static final Rules TODAY = new Rules(Count.TAKE, Id.NUMBER, Day.UTC, Order.ARRIVAL, Map.of());

    Rules {
        if (count == null || id == null || day == null || order == null) throw new Invalid("rules", null, "Each rule needs a choice.");
        sites = sites == null ? Map.of() : Map.copyOf(sites);
    }
}
