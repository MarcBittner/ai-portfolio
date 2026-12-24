package ringcheck.core;

import java.time.Duration;
import java.time.Instant;
import java.time.ZoneId;
import java.time.format.DateTimeFormatter;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.Set;
import java.util.stream.Collectors;

import static ringcheck.core.Repair.*;

/** Tries repairs from the smallest to the largest on a copy of the device and picks the first that makes tonight right. */
public final class Planner {
    /** Long enough to cover the night of a clock change and the night after it. */
    private static final Duration LISTED = Duration.ofHours(72);

    public record Situation(Wish wish, Held held, Document current, boolean reachable, boolean phonePush, Set<Repair> knownNotToWork) {}

    public record Option(Repair repair, String label, boolean works, String why) {}

    /** document is what to send, null when nothing goes to the device. */
    public record Plan(Repair chosen, List<Option> options, Document document) {}

    private Planner() {}

    public static Plan plan(Situation s, Night night) {
        List<Outcome> wrong = night.judge(s.wish(), s.held()).stream().filter(Outcome::wrong).toList();
        if (wrong.isEmpty()) return new Plan(null, List.of(), null);

        List<Option> options = new ArrayList<>();
        if (!s.reachable()) {
            options.add(new Option(RESEND, RESEND.label, false, "The device is offline or not answering. It asks for version "
                    + s.current().version() + " when it connects again, and that may be too late."));
        } else {
            for (Repair repair : List.of(RESEND, REISSUE, RING_TIMES)) {
                Document document = document(repair, s, night.now());
                Option option = tryOut(repair, document, s, night);
                options.add(option);
                if (option.works()) return new Plan(repair, options, document);
            }
        }
        Option phone = phone(s.phonePush(), wrong);
        options.add(phone);
        return new Plan(phone.works() ? PHONE : null, options, null);
    }

    private static Document document(Repair repair, Situation s, Instant now) {
        if (repair == RESEND) return s.current();
        int next = Math.max(s.current().version(), s.held().version()) + 1;
        Document plain = Document.plain(next, s.wish(), Firmware.parse(s.held().firmware()), now);
        if (repair == REISSUE) return plain;
        Instant until = now.plus(LISTED);
        return plain.withRingTimes(Night.promised(s.wish(), now, until), now, until);
    }

    private static Option tryOut(Repair repair, Document document, Situation s, Night night) {
        String firmware = s.held().firmware();
        if (repair == RESEND && document.version() <= s.held().version()) {
            return no(repair, "The device already holds version " + s.held().version() + " and ignores a version it has.");
        }
        if (s.knownNotToWork().contains(repair)) {
            return no(repair, repair == RING_TIMES
                    ? "A device on firmware " + firmware + " confirmed exact ring times and then dropped them."
                    : "This device confirmed that and kept its old content.");
        }
        if (repair == RING_TIMES && !Firmware.parse(firmware).knowsRingTimes()) {
            return no(repair, "Firmware " + firmware + " does not know exact ring times. Firmware 3.4 and later does.");
        }
        List<Outcome> after = night.judge(s.wish(), s.held().apply(document));
        String result = after.stream().map(o -> Causes.result(o, s.wish().zone())).distinct().collect(Collectors.joining(", "));
        return after.stream().noneMatch(Outcome::wrong)
                ? new Option(repair, repair.label, true, "After version " + document.version() + " it " + (result.isEmpty() ? "stays silent, as asked" : result) + "."
                        + (repair == RING_TIMES ? runsOut(document, s.wish().zone()) : ""))
                : no(repair, "After version " + document.version() + " it still " + result + ".");
    }

    /** The recurring rule takes over when the list ends. That matters when the clock it was sent with is wrong by then. */
    private static String runsOut(Document d, ZoneId zone) {
        Instant end = d.ringAtUntil();
        if (d.clock().offsetAt(end).equals(zone.getRules().getOffset(end))) return "";
        return " The list ends on " + DateTimeFormatter.ofPattern("EEE d MMMM 'at' HH:mm", Locale.US).format(end.atZone(zone))
                + ". The check on the evening before then asks for the new offset.";
    }

    private static Option phone(boolean push, List<Outcome> wrong) {
        if (!push) return no(PHONE, "Phone notifications are off for this customer. Someone has to call.");
        String backup = wrong.stream().anyMatch(Outcome::needsBackup)
                ? "The phone rings at the promised time, and is called off if the device comes right before then. " : "";
        String warning = wrong.stream().anyMatch(Outcome::needsWarning)
                ? "No phone can silence the device, so it asks the customer to switch that alarm off by hand before bed." : "";
        return new Option(PHONE, PHONE.label, true, (backup + warning).strip());
    }

    private static Option no(Repair repair, String why) {
        return new Option(repair, repair.label, false, why);
    }
}
