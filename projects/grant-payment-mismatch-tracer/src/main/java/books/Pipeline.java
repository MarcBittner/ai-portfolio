package books;

import java.time.Instant;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.time.ZonedDateTime;
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Random;
import java.util.Set;

/** Four services that only talk through messages, each with its own rows. */
final class Pipeline {
    record AwardEvent(String grantId, Data.Version v) {
        String type() {
            return v.version() == 1 ? "AwardApproved" : "AwardAmended";
        }
    }

    record Installment(String paymentId, String grantId, long cents, Instant releaseAt, int awardVersion) {}

    record Posting(String paymentId, String grantId, long cents, Instant paidAt, int fiscalYear) {}

    record Log(String grantId, String service, String text) {}

    record Result(List<Installment> schedule, List<Posting> ledger, List<Posting> report, List<Log> log) {}

    static int fiscalYear(Instant when, ZoneId zone) {
        ZonedDateTime t = when.atZone(zone);
        return t.getMonthValue() >= 7 ? t.getYear() + 1 : t.getYear();
    }

    static long[] split(long cents, int parts, boolean exact) {
        long[] out = new long[parts];
        for (int i = 0; i < parts; i++) {
            out[i] = exact
                    ? cents / parts + (i < cents % parts ? 1 : 0)
                    : Math.round((double) cents / parts / 100) * 100;
        }
        return out;
    }

    /** Delivery for the guided walk: in order, with one payment message redelivered. */
    static Result run(Set<Fix> fixes) {
        return run(fixes, null);
    }

    /** With a Random, award events arrive shuffled and any message may arrive twice. */
    static Result run(Set<Fix> fixes, Random chaos) {
        List<Log> log = new ArrayList<>();

        List<AwardEvent> awards = new ArrayList<>();
        for (Data.Grant g : Data.GRANTS) {
            for (Data.Version v : g.versions()) awards.add(new AwardEvent(g.id(), v));
        }
        if (chaos != null) {
            redeliver(awards, chaos);
            Collections.shuffle(awards, chaos);
        }

        Map<String, List<Installment>> schedules = new HashMap<>();
        Map<String, Integer> seenVersion = new HashMap<>();
        for (AwardEvent e : awards) {
            Data.Grant g = Data.grant(e.grantId());
            String name = e.type() + " v" + e.v().version() + " for " + money(e.v().cents());
            boolean amendments = fixes.contains(Fix.AMENDMENTS);
            if (!amendments && e.v().version() > 1) {
                log.add(new Log(g.id(), "Payments", name + " received. No handler for this type, message dropped."));
                continue;
            }
            if (amendments && e.v().version() <= seenVersion.getOrDefault(g.id(), 0)) {
                log.add(new Log(g.id(), "Payments", name + " is older than or equal to what is scheduled. Ignored."));
                continue;
            }
            seenVersion.put(g.id(), e.v().version());
            List<Installment> built = new ArrayList<>();
            long[] shares = split(e.v().cents(), e.v().installments(), fixes.contains(Fix.SPLIT));
            for (int i = 0; i < shares.length; i++) {
                built.add(new Installment(g.id() + "-P" + (i + 1), g.id(), shares[i], g.releases().get(i), e.v().version()));
            }
            // A redelivered approval overwrites by payment id, so it cannot double the schedule.
            schedules.put(g.id(), built);
            log.add(new Log(g.id(), "Payments", name + " received. Scheduled " + shares.length + " installment(s)."));
        }

        List<Installment> schedule = new ArrayList<>();
        for (Data.Grant g : Data.GRANTS) schedule.addAll(schedules.getOrDefault(g.id(), List.of()));

        List<Installment> released = new ArrayList<>(schedule);
        if (chaos != null) {
            redeliver(released, chaos);
            Collections.shuffle(released, chaos);
        } else {
            schedule.stream().filter(i -> i.paymentId().equals("G-103-P1")).findFirst().ifPresent(released::add);
        }

        Map<String, Posting> posted = new HashMap<>();
        List<Posting> ledger = new ArrayList<>();
        ZoneId reportZone = fixes.contains(Fix.FISCAL) ? Data.FOUNDATION_ZONE : ZoneOffset.UTC;
        for (Installment i : released) {
            if (fixes.contains(Fix.ONCE) && posted.containsKey(i.paymentId())) {
                log.add(new Log(i.grantId(), "Finance", "PaymentReleased " + i.paymentId() + " arrived again. Already posted, ignored."));
                continue;
            }
            Posting p = new Posting(i.paymentId(), i.grantId(), i.cents(), i.releaseAt(), fiscalYear(i.releaseAt(), reportZone));
            boolean again = posted.put(i.paymentId(), p) != null;
            ledger.add(p);
            log.add(new Log(i.grantId(), "Finance", "PaymentReleased " + i.paymentId() + (again ? " arrived again. Posted " : " received. Posted ") + money(i.cents()) + "."));
        }

        List<Posting> report = new ArrayList<>(ledger);
        for (Posting p : report) {
            log.add(new Log(p.grantId(), "Reporting", p.paymentId() + " paid " + p.paidAt() + " (UTC), counted in FY" + p.fiscalYear() + "."));
        }
        return new Result(schedule, ledger, report, log);
    }

    private static <T> void redeliver(List<T> messages, Random chaos) {
        List<T> extra = new ArrayList<>();
        for (T m : messages) if (chaos.nextInt(5) == 0) extra.add(m);
        messages.addAll(extra);
    }

    static String money(long cents) {
        return String.format(java.util.Locale.US, "$%,d.%02d", cents / 100, cents % 100);
    }

    private Pipeline() {}
}
