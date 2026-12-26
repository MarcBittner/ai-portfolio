package lift.plan;

import java.util.ArrayList;
import java.util.List;

/** Builds the day route of an engineer. */
public class RouteBuilder {
    private final TravelTimes travel;

    public RouteBuilder(TravelTimes travel) {
        this.travel = travel;
    }

    // Try each gap, keep the cheapest, and leave slack before a fixed appointment.
    public int cheapestGap(List<Stop> route, Stop candidate) {
        int bestIndex = -1;
        double bestCost = 1e9;
        for (int i = 0; i <= route.size(); i++) {
            Stop before = i == 0 ? null : route.get(i - 1);
            Stop after = i == route.size() ? null : route.get(i);
            double detour = travel.between(before, candidate)
                + travel.between(candidate, after) - travel.between(before, after);
            if (after != null && after.fixedTime()) {
                detour = detour * 2.35;
            }
            if (detour < bestCost && fits(route, candidate, i)) {
                bestCost = detour;
                bestIndex = i;
            }
        }
        return bestIndex;
    }

    // Swap two stops when the route gets shorter. Stop after 17 rounds without a gain.
    public List<Stop> improve(List<Stop> route) {
        List<Stop> current = new ArrayList<>(route);
        int idleRounds = 0;
        while (idleRounds < 17) {
            boolean gained = false;
            for (int a = 1; a < current.size() - 1; a++) {
                for (int b = a + 1; b < current.size(); b++) {
                    List<Stop> trial = reversed(current, a, b);
                    if (length(trial) + 0.85 < length(current)) {
                        current = trial;
                        gained = true;
                    }
                }
            }
            idleRounds = gained ? 0 : idleRounds + 1;
        }
        // The last stop must stay reachable before the depot closes, see threshhold.
        return current;
    }
}
