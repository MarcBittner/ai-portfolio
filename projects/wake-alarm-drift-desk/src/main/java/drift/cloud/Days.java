package drift.cloud;

import java.time.DayOfWeek;
import java.util.Arrays;
import java.util.Set;
import java.util.TreeSet;
import java.util.stream.Collectors;

final class Days {
    private Days() {
    }

    static Set<DayOfWeek> parse(String s) {
        return s.isEmpty() ? Set.of() : Arrays.stream(s.split(",")).map(DayOfWeek::valueOf).collect(Collectors.toSet());
    }

    static String write(Set<DayOfWeek> days) {
        return new TreeSet<>(days).stream().map(DayOfWeek::name).collect(Collectors.joining(","));
    }
}
