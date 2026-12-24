package ringcheck.core;

import com.fasterxml.jackson.annotation.JsonFormat;
import java.time.DayOfWeek;
import java.time.LocalDate;
import java.time.LocalTime;
import java.time.format.TextStyle;
import java.util.List;
import java.util.Locale;
import java.util.Objects;
import java.util.Set;
import java.util.stream.Collectors;

/** One recurring wake-up, in the customer's wall-clock time. */
public record Alarm(
        String id,
        @JsonFormat(pattern = "HH:mm") LocalTime time,
        Set<DayOfWeek> days,
        Boolean on,
        Set<LocalDate> skip) {

    public Alarm {
        if (id == null || id.isBlank() || id.length() > 40) throw new BadInput("Every alarm needs an id of 1 to 40 characters.");
        if (time == null) throw new BadInput("Alarm " + id + " needs a time such as 06:30.");
        if (days == null || days.isEmpty()) throw new BadInput("Alarm " + id + " needs at least one day.");
        days = Set.copyOf(days);
        on = on == null || on;
        skip = skip == null ? Set.of() : Set.copyOf(skip);
        if (skip.size() > 30) throw new BadInput("Alarm " + id + " can skip at most 30 dates.");
    }

    boolean ringsOn(LocalDate date) {
        return on && days.contains(date.getDayOfWeek()) && !skip.contains(date);
    }

    public static List<Alarm> checked(List<Alarm> alarms) {
        if (alarms == null || alarms.isEmpty() || alarms.size() > 5) throw new BadInput("Give 1 to 5 alarms.");
        if (alarms.stream().anyMatch(Objects::isNull)) throw new BadInput("An alarm in the list is empty.");
        if (alarms.stream().map(Alarm::id).distinct().count() < alarms.size()) throw new BadInput("Alarm ids must differ.");
        return List.copyOf(alarms);
    }

    public String words() {
        String when = days.size() == 7 ? "every day" : days.stream().sorted()
                .map(d -> d.getDisplayName(TextStyle.SHORT, Locale.US)).collect(Collectors.joining(" "));
        String skips = skip.isEmpty() ? "" : ", skips " + skip.stream().sorted().map(LocalDate::toString).collect(Collectors.joining(" "));
        return time + " " + when + skips + (on ? "" : " (off)");
    }
}
