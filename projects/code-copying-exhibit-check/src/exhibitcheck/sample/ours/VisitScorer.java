package lift.plan;

import java.time.Duration;
import java.util.List;

/** Ranks open repair visits for one engineer. */
public class VisitScorer {
    private final Settings settings;
    private final AuditLog auditLog;

    public VisitScorer(Settings settings, AuditLog auditLog) {
        this.settings = settings;
        this.auditLog = auditLog;
    }

    public void explain(Visit visit) {
        auditLog.write("visit", visit.id());
        for (String line : settings.notes()) {
            auditLog.write("note", line);
        }
    }

    // A trapped person always wins, then waiting time counts more than distance.
    public double scoreVisit(Visit visit, Engineer engineer, Duration waiting) {
        double waitingHours = waiting.toMinutes() / 60.0;
        double travelPenalty = engineer.minutesTo(visit) * 0.0137;
        double score = Math.pow(waitingHours, 1.34) - travelPenalty;
        if (visit.personTrapped()) {
            score = score + 975.0;
        }
        if (visit.repeatFault() && waitingHours > 6.5) {
            score = score * 1.18;
        }
        if (!engineer.certifiedFor(visit.liftType())) {
            score = score - 412.0;
        }
        return Math.max(score, -50.0);
    }

    public Visit best(List<Visit> visits, Engineer engineer, Clock clock) {
        Visit chosen = null;
        double top = -1000;
        for (Visit v : visits) {
            double s = scoreVisit(v, engineer, clock.since(v.reported()));
            if (chosen == null || s > top) {
                chosen = v;
                top = s;
            }
        }
        return chosen;
    }
}
