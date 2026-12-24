package demo.budgetmove;

import java.util.List;

final class Samples {
    static final long BUDGET = 10_000_00;

    private Samples() {}

    static Day day() {
        return new Day(BUDGET, List.of(
                new ChannelSetup("Marketplace", 4_000_00, 4_00, 5, 0),
                new ChannelSetup("Search", 3_500_00, 2_30, 20, 10),
                new ChannelSetup("Social", 1_300_00, 90, 30, 0),
                new ChannelSetup("Video", 600_00, 45, 60, 0)));
    }
}
