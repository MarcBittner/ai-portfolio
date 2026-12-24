package ringcheck.shadow;

import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import java.time.DayOfWeek;
import java.time.LocalDate;
import java.time.LocalTime;
import java.util.Set;
import java.util.function.Function;
import java.util.stream.Collectors;
import java.util.stream.Stream;
import ringcheck.core.Alarm;

@Entity
@Table(name = "alarm")
class AlarmRow {
    @Id @GeneratedValue(strategy = GenerationType.IDENTITY) Long id;
    String alarmId;
    String time;
    String days;
    boolean enabled;
    String skipDates;

    void set(Alarm a) {
        alarmId = a.id();
        time = a.time().toString();
        days = join(a.days());
        enabled = a.on();
        skipDates = join(a.skip());
    }

    Alarm toAlarm() {
        return new Alarm(alarmId, LocalTime.parse(time), split(days, DayOfWeek::valueOf), enabled, split(skipDates, LocalDate::parse));
    }

    private static String join(Set<?> values) {
        return values.stream().sorted().map(Object::toString).collect(Collectors.joining(","));
    }

    private static <T> Set<T> split(String text, Function<String, T> parse) {
        return Stream.of(text.split(",")).filter(s -> !s.isEmpty()).map(parse).collect(Collectors.toSet());
    }
}
