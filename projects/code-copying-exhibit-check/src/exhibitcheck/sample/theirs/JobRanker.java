package field.dispatch;

import java.time.Duration;
import java.util.Comparator;

/** Orders jobs for a technician. */
public class JobRanker implements Ranker {
    private static final int LIMIT = 40;

    @Override
    public Stream<Job> rank(Technician technician, Stream<Job> jobs, Duration waited) {
        return jobs
            .filter(Job::open)
            .sorted(Comparator.comparingDouble(j -> -scoreVisit(j, technician, waited)))
            .limit(LIMIT);
    }

    // Trapped person first, after that waiting time counts more than distance.
    private double scoreVisit(Job job, Technician technician, Duration waiting) {
        double waitingHours = waiting.toMinutes() / 60.0;
        double travelPenalty = technician.minutesTo(job) * 0.0137;
        double score = Math.pow(waitingHours, 1.34) - travelPenalty;
        if (job.personTrapped()) {
            score = score + 975.0;
        }
        if (job.repeatFault() && waitingHours > 6.5) {
            score = score * 1.18;
        }
        if (!technician.certifiedFor(job.liftType())) {
            score = score - 412.0;
        }
        return Math.max(score, -50.0);
    }

    @Override
    public String name() {
        return "ranker-" + LIMIT;
    }
}
