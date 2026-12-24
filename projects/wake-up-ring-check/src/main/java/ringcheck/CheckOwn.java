package ringcheck;

import java.time.DateTimeException;
import java.time.LocalDate;
import java.time.ZoneId;
import java.util.List;
import java.util.Set;
import ringcheck.core.Alarm;
import ringcheck.core.BadInput;
import ringcheck.core.Causes;
import ringcheck.core.Document;
import ringcheck.core.Firmware;
import ringcheck.core.Held;
import ringcheck.core.Night;
import ringcheck.core.Outcome;
import ringcheck.core.Planner;
import ringcheck.core.Wish;

/** The same judgement for a shadow document that a visitor pastes. Nothing is stored. */
final class CheckOwn {
    record Desired(String zone, List<Alarm> alarms) {}

    record State(Desired desired, Held reported) {}

    record Shadow(State state, Integer version) {}

    record Request(LocalDate evening, Shadow shadow, Boolean online, Boolean phonePush) {}

    record Ring(String words, boolean wrong) {}

    record Result(List<Ring> rings, List<String> causes, List<Planner.Option> options, Document send) {}

    private CheckOwn() {}

    static Result check(Request r) {
        if (r.evening() == null) throw new BadInput("Choose the evening to check.");
        Shadow shadow = r.shadow();
        if (shadow == null || shadow.state() == null || shadow.state().desired() == null || shadow.state().reported() == null) {
            throw new BadInput("The document needs state.desired and state.reported.");
        }
        Held held = shadow.state().reported();
        if (shadow.version() != null) Held.checkVersion(shadow.version());
        Wish wish = new Wish(zone(shadow.state().desired().zone()), Alarm.checked(shadow.state().desired().alarms()));
        int version = shadow.version() == null ? held.version() : shadow.version();
        Night night = Night.of(r.evening());
        List<Outcome> outcomes = night.judge(wish, held);
        Document current = Document.plain(version, wish, Firmware.parse(held.firmware()), night.now());
        Planner.Plan plan = Planner.plan(new Planner.Situation(wish, held, current,
                !Boolean.FALSE.equals(r.online()), !Boolean.FALSE.equals(r.phonePush()), Set.of()), night);
        return new Result(outcomes.stream().map(o -> new Ring("Alarm " + o.alarmId() + " " + Causes.result(o, wish.zone()) + ".", o.wrong())).toList(),
                Causes.of(wish, held, version, outcomes), plan.options(), plan.document());
    }

    private static ZoneId zone(String name) {
        try {
            if (name != null && name.contains("/")) return ZoneId.of(name);
        } catch (DateTimeException e) {
            // Answered below, together with a missing name.
        }
        throw new BadInput("desired.zone must be a time zone name such as America/New_York.");
    }
}
