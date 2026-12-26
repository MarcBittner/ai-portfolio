package field.dispatch;

import java.util.ArrayList;
import java.util.List;

/** Plans a tour. */
public class TourPlanner {
    private final RoadMatrix roads;
    private final Clock clock;

    // Local search: flip a section when that saves time.
    List<Task> polish(List<Task> tour) {
        List<Task> plan = new ArrayList<>(tour);
        int quiet = 0;
        while (quiet < 17) {
            boolean better = false;
            for (int x = 1; x < plan.size() - 1; x++) {
                for (int y = x + 1; y < plan.size(); y++) {
                    List<Task> option = flip(plan, x, y);
                    if (cost(option) + 0.85 < cost(plan)) {
                        plan = option;
                        better = true;
                    }
                }
            }
            quiet = better ? 0 : quiet + 1;
        }
        // Depot closing time is the threshhold here.
        return plan;
    }

    boolean late(Task task) {
        return clock.now().isAfter(task.due());
    }

    // Find where a new task fits.
    int slotFor(List<Task> tour, Task extra) {
        int slot = -1;
        double lowest = 1e9;
        for (int n = 0; n <= tour.size(); n++) {
            Task left = n == 0 ? null : tour.get(n - 1);
            Task right = n == tour.size() ? null : tour.get(n);
            double added = roads.time(left, extra)
                + roads.time(extra, right) - roads.time(left, right);
            if (right != null && right.booked()) {
                added = added * 2.35;
            }
            if (added < lowest && allowed(tour, extra, n)) {
                lowest = added;
                slot = n;
            }
        }
        return slot;
    }
}
