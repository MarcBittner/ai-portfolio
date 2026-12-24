package ringcheck.core;

import java.time.Duration;
import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.function.Function;

import static ringcheck.core.Outcome.Verdict.*;

/** The hours between this evening and tomorrow midday, and what rings in them. */
public record Night(Instant now, Instant until) {
    static final Duration TOLERANCE = Duration.ofMinutes(2);
    /** A ring this long after the last promised hour still belongs to this morning. */
    private static final Duration OVERRUN = Duration.ofHours(3);

    /** The check runs at 20:00 Pacific, when every customer from coast to coast is in bed or about to be. */
    public static Night of(LocalDate evening) {
        Instant now = evening.atTime(20, 0).atZone(ZoneId.of("America/Los_Angeles")).toInstant();
        return new Night(now, now.plus(Duration.ofHours(14)));
    }

    public static List<RingAt> promised(Wish wish, Instant from, Instant to) {
        return recurring(wish.alarms(), wall -> wall.atZone(wish.zone()).toInstant(), from, to);
    }

    public static List<RingAt> actual(Held held, Instant from, Instant to) {
        // A clock that runs ahead reaches the alarm time early.
        Duration drift = Duration.ofSeconds(held.driftSeconds());
        Instant start = from.plus(drift);
        Instant end = to.plus(drift);
        List<RingAt> rings = new ArrayList<>();
        Instant ruleFrom = start;
        if (held.ringAtUntil() != null) {
            held.ringAt().stream().filter(r -> !r.at().isBefore(start) && !r.at().isAfter(end) && r.at().isBefore(held.ringAtUntil())).forEach(rings::add);
            if (held.ringAtUntil().isAfter(start)) ruleFrom = held.ringAtUntil();
        }
        rings.addAll(recurring(held.alarms(), held.clock()::instant, ruleFrom, end));
        return rings.stream().map(r -> new RingAt(r.id(), r.at().minus(drift))).sorted(Comparator.comparing(RingAt::at)).toList();
    }

    public List<Outcome> judge(Wish wish, Held held) {
        List<RingAt> rings = new ArrayList<>(actual(held, now, until.plus(OVERRUN)));
        List<Outcome> outcomes = new ArrayList<>();
        for (RingAt want : promised(wish, now, until)) {
            RingAt got = rings.stream().filter(r -> r.id().equals(want.id()))
                    .min(Comparator.comparing(r -> Duration.between(want.at(), r.at()).abs())).orElse(null);
            rings.remove(got);
            outcomes.add(new Outcome(want.id(), want.at(), got == null ? null : got.at(), verdict(want.at(), got)));
        }
        rings.stream().filter(r -> !r.at().isAfter(until)).forEach(r -> outcomes.add(new Outcome(r.id(), null, r.at(), UNWANTED)));
        return outcomes;
    }

    private static Outcome.Verdict verdict(Instant want, RingAt got) {
        if (got == null) return SILENT;
        Duration late = Duration.between(want, got.at());
        if (late.abs().compareTo(TOLERANCE) <= 0) return ON_TIME;
        return late.isNegative() ? EARLY : LATE;
    }

    private static List<RingAt> recurring(List<Alarm> alarms, Function<LocalDateTime, Instant> clock, Instant from, Instant to) {
        LocalDate first = from.atOffset(ZoneOffset.UTC).toLocalDate().minusDays(1);
        LocalDate last = to.atOffset(ZoneOffset.UTC).toLocalDate().plusDays(1);
        return first.datesUntil(last.plusDays(1))
                .flatMap(date -> alarms.stream().filter(a -> a.ringsOn(date)).map(a -> new RingAt(a.id(), clock.apply(date.atTime(a.time())))))
                .filter(r -> !r.at().isBefore(from) && !r.at().isAfter(to))
                .sorted(Comparator.comparing(RingAt::at)).toList();
    }
}
