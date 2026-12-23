package books;

import java.util.EnumSet;
import java.util.Set;

public enum Fix {
    SPLIT("split", "Awards to Payments",
            "Split an award so the installments add up to it",
            "Give each installment the whole-cent share and hand the leftover cents to the first ones.",
            "Rounding each share on its own can lose or create cents on any award that does not divide evenly.",
            "The installments of one award are no longer all identical."),
    AMENDMENTS("amendments", "Awards to Payments",
            "Rebuild the schedule from the newest award version",
            "Payments handles every award event, keeps the highest version it has seen and replaces the schedule.",
            "An amendment changes the money. A consumer that only listens for approvals keeps paying the old amount.",
            "Every award event must carry a version number, and released installments need a rule of their own."),
    ONCE("once", "Payments to Finance",
            "Post each payment once",
            "Finance keys each ledger entry on the payment id and ignores a message it has already posted.",
            "The message broker delivers at least once. Retries are normal, so the consumer has to absorb them.",
            "The ledger needs a unique key per payment, kept for as long as a message can be redelivered."),
    FISCAL("fiscal", "Finance to Reporting",
            "Report in the foundation's own time zone",
            "Reporting converts each posting to the foundation's time zone before it picks the fiscal year.",
            "A payment on the evening of June 30 is already July 1 in UTC and lands in the next year.",
            "Each foundation's time zone becomes data that reporting has to hold.");

    public final String key;
    public final String boundary;
    public final String title;
    public final String decision;
    public final String why;
    public final String cost;

    Fix(String key, String boundary, String title, String decision, String why, String cost) {
        this.key = key;
        this.boundary = boundary;
        this.title = title;
        this.decision = decision;
        this.why = why;
        this.cost = cost;
    }

    static Set<Fix> parse(String csv) {
        Set<Fix> on = EnumSet.noneOf(Fix.class);
        if (csv == null || csv.isBlank()) return on;
        for (String k : csv.split(",")) {
            Fix match = null;
            for (Fix f : values()) if (f.key.equals(k)) match = f;
            if (match == null) throw new IllegalArgumentException("unknown fix: " + k);
            on.add(match);
        }
        return on;
    }
}
