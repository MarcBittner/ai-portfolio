package ringcheck.core;

import java.time.DateTimeException;
import java.time.DayOfWeek;
import java.time.Duration;
import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.time.temporal.TemporalAdjusters;
import java.time.zone.ZoneOffsetTransitionRule;
import java.time.zone.ZoneOffsetTransitionRule.TimeDefinition;
import java.time.zone.ZoneRules;
import java.util.List;
import java.util.Locale;
import java.util.TimeZone;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * The time zone string small devices carry in place of a time zone database, such as EST5EDT,M3.2.0,M11.1.0.
 * In that notation the sign is reversed: EST5 lies five hours behind UTC.
 */
public final class PosixTz {
    /** Month, week (5 means last) and day (0 is Sunday), with the wall-clock time counted from midnight. */
    private record Change(int month, int week, int day, Duration time) {
        LocalDateTime in(int year) {
            DayOfWeek dow = DayOfWeek.of(day == 0 ? 7 : day);
            LocalDate first = LocalDate.of(year, month, 1);
            LocalDate date = week == 5 ? first.with(TemporalAdjusters.lastInMonth(dow))
                    : first.with(TemporalAdjusters.dayOfWeekInMonth(week, dow));
            return date.atStartOfDay().plus(time);
        }

        @Override
        public String toString() {
            return "M" + month + "." + week + "." + day + (time.equals(Duration.ofHours(2)) ? "" : "/" + hours(time.toSeconds()));
        }
    }

    private static final String NAME = "([A-Za-z]{3,6}|<[+\\-A-Za-z0-9]{3,8}>)";
    private static final String TIME = "([+-]?\\d{1,3}(?::\\d{2}){0,2})";
    private static final String CHANGE = ",M(\\d{1,2})\\.([1-5])\\.([0-6])(?:/" + TIME + ")?";
    private static final Pattern FORM = Pattern.compile(NAME + TIME + "(?:" + NAME + TIME + "?" + CHANGE + CHANGE + ")?");

    private final String text;
    private final ZoneOffset standard;
    private final ZoneOffset summer;
    private final Change start;
    private final Change end;

    private PosixTz(String text, ZoneOffset standard, ZoneOffset summer, Change start, Change end) {
        this.text = text;
        this.standard = standard;
        this.summer = summer;
        this.start = start;
        this.end = end;
    }

    public static PosixTz parse(String text) {
        Matcher m = FORM.matcher(text);
        if (!m.matches()) throw new BadInput("'" + text + "' is not a TZ string such as EST5EDT,M3.2.0,M11.1.0 or MST7.");
        try {
            ZoneOffset standard = offset(-seconds(m.group(2)));
            if (m.group(3) == null) return new PosixTz(text, standard, null, null, null);
            ZoneOffset summer = m.group(4) == null
                    ? offset(standard.getTotalSeconds() + 3600) : offset(-seconds(m.group(4)));
            return new PosixTz(text, standard, summer, change(m, 5), change(m, 9));
        } catch (DateTimeException e) {
            throw new BadInput("'" + text + "' has a number out of range.");
        }
    }

    public static PosixTz of(ZoneId zone, Instant now) {
        ZoneRules rules = zone.getRules();
        List<ZoneOffsetTransitionRule> changes = rules.getTransitionRules();
        PosixTz tz;
        if (changes.isEmpty()) {
            ZoneOffset only = rules.getOffset(now);
            tz = parse(name(zone, false, only) + hours(-only.getTotalSeconds()));
        } else {
            ZoneOffsetTransitionRule spring = changes.stream()
                    .filter(r -> r.getOffsetAfter().getTotalSeconds() > r.getOffsetBefore().getTotalSeconds()).findFirst().orElseThrow();
            ZoneOffsetTransitionRule autumn = changes.stream().filter(r -> r != spring).findFirst().orElseThrow();
            ZoneOffset std = spring.getOffsetBefore();
            ZoneOffset dst = spring.getOffsetAfter();
            tz = parse(name(zone, false, std) + hours(-std.getTotalSeconds())
                    + name(zone, true, dst) + (dst.getTotalSeconds() - std.getTotalSeconds() == 3600 ? "" : hours(-dst.getTotalSeconds()))
                    + "," + change(spring) + "," + change(autumn));
        }
        for (int day = 0; day < 366; day += 7) {
            Instant at = now.plus(Duration.ofDays(day));
            if (!tz.offsetAt(at).equals(rules.getOffset(at))) throw new BadInput(zone + " has clock changes that no TZ string can hold.");
        }
        return tz;
    }

    ZoneOffset offsetAt(Instant at) {
        if (summer == null) return standard;
        int year = at.atOffset(standard).getYear();
        Instant on = start.in(year).toInstant(standard);
        Instant off = end.in(year).toInstant(summer);
        boolean isSummer = on.isBefore(off)
                ? !at.isBefore(on) && at.isBefore(off)
                : !at.isBefore(on) || at.isBefore(off);
        return isSummer ? summer : standard;
    }

    /** A time that happens twice means the first one. A time that is skipped moves on by the size of the gap. */
    Instant instant(LocalDateTime wall) {
        if (summer != null) {
            Instant asSummer = wall.toInstant(summer);
            if (offsetAt(asSummer).equals(summer)) return asSummer;
        }
        return wall.toInstant(standard);
    }

    @Override
    public String toString() {
        return text;
    }

    private static ZoneOffset offset(int seconds) {
        return ZoneOffset.ofTotalSeconds(seconds);
    }

    private static Change change(Matcher m, int group) {
        int month = Integer.parseInt(m.group(group));
        if (month < 1 || month > 12) throw new DateTimeException("month");
        Duration time = m.group(group + 3) == null ? Duration.ofHours(2) : Duration.ofSeconds(seconds(m.group(group + 3)));
        return new Change(month, Integer.parseInt(m.group(group + 1)), Integer.parseInt(m.group(group + 2)), time);
    }

    private static Change change(ZoneOffsetTransitionRule rule) {
        int from = rule.getDayOfMonthIndicator();
        int week = from < 0 || from > 22 ? 5 : (from + 6) / 7;
        int time = rule.isMidnightEndOfDay() ? 86_400 : rule.getLocalTime().toSecondOfDay();
        if (rule.getTimeDefinition() == TimeDefinition.UTC) time += rule.getOffsetBefore().getTotalSeconds();
        if (rule.getTimeDefinition() == TimeDefinition.STANDARD) {
            time += rule.getOffsetBefore().getTotalSeconds() - rule.getStandardOffset().getTotalSeconds();
        }
        return new Change(rule.getMonth().getValue(), week, rule.getDayOfWeek().getValue() % 7, Duration.ofSeconds(time));
    }

    private static String name(ZoneId zone, boolean summer, ZoneOffset offset) {
        String known = TimeZone.getTimeZone(zone).getDisplayName(summer, TimeZone.SHORT, Locale.US);
        if (known.matches("[A-Z]{3,6}")) return known;
        return "<" + (offset.getTotalSeconds() == 0 ? "+00" : offset.getId().replace(":00", "").replace(":", "")) + ">";
    }

    private static int seconds(String time) {
        String[] parts = time.replaceFirst("[+-]", "").split(":");
        int total = 0;
        for (int i = 0; i < 3; i++) total = total * 60 + (i < parts.length ? Integer.parseInt(parts[i]) : 0);
        return time.startsWith("-") ? -total : total;
    }

    private static String hours(long seconds) {
        long abs = Math.abs(seconds);
        String minutes = abs % 3600 == 0 ? "" : String.format(":%02d", abs % 3600 / 60);
        return (seconds < 0 ? "-" : "") + abs / 3600 + minutes;
    }
}
