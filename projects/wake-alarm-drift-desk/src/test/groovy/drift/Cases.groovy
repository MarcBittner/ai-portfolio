package drift

import drift.rule.Held
import drift.rule.Routine

import java.time.DayOfWeek
import java.time.Instant
import java.time.LocalTime
import java.time.ZoneId

import static java.time.DayOfWeek.*

class Cases {
    static final List<DayOfWeek> DAILY = DayOfWeek.values().toList()
    static final List<DayOfWeek> WORK = [MONDAY, TUESDAY, WEDNESDAY, THURSDAY, FRIDAY]
    static final String LA = 'America/Los_Angeles'
    /** Saturday 13 March 2027, 21:00 Pacific, five hours before the clocks go forward. */
    static final Instant NIGHT = Instant.parse('2027-03-14T05:00:00Z')

    static Routine routine(String wake, List<DayOfWeek> days = DAILY, String zone = LA, boolean on = true) {
        new Routine(LocalTime.parse(wake), days as Set, on, ZoneId.of(zone))
    }

    /** clock: a zone name for firmware that knows the rules, minutes for firmware that holds one fixed offset. */
    static Held held(String wake, List<DayOfWeek> days = DAILY, Object clock = LA, boolean on = true, long revision = 7) {
        def fixed = clock instanceof Integer
        new Held(revision, LocalTime.parse(wake), days as Set, on, fixed ? clock : null, fixed ? null : ZoneId.of(clock as String))
    }
}
