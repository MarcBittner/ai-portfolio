package desk;

import java.util.List;

final class Views {
    private Views() {
    }

    record Row(long id, String name, String legacy, int legacyGroup, String modern, int modernGroup,
               String modernReason, Area area) {
    }

    record Difference(Area area, String title, String policy, String finding, boolean newServiceWrong,
                      int affected, List<String> examples, boolean resolved, String resolution) {
    }

    record Event(long id, String summary, String status, int attempts) {
    }

    record State(int total, int matching, int open, boolean routedToNew, boolean downstreamUp,
                 List<Difference> differences, List<Row> rows, List<Event> events) {
    }
}
