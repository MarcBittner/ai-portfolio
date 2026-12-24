package drift.cloud;

import com.fasterxml.jackson.annotation.JsonInclude;
import drift.rig.DeviceRig;
import drift.rule.Desired;
import drift.rule.Held;
import drift.rule.Merge;
import drift.rule.RepairPlan;
import drift.rule.Routine;
import drift.rule.Situation;
import drift.rule.Verdict;
import drift.rule.Words;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.time.DayOfWeek;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneId;
import java.util.Comparator;
import java.util.List;
import java.util.Map;
import java.util.Set;

/** What the screens show. Nothing here is stored: every read judges the devices again from the current facts. */
@Service
public class Board {
    private static final ZoneId OFFICE = ZoneId.of("America/Los_Angeles");
    private static final Duration TONIGHT = Duration.ofHours(24);

    public enum Group { TONIGHT, LATER, FINE }

    public record Row(String id, String room, String firmware, String zone, boolean online, Group group, Verdict.Kind verdict,
                      String outcome, String why, RepairPlan.Cause cause, RepairPlan.Action action, Instant wanted, Instant actual,
                      Instant deadline, String wantedAt, String actualAt, String delivery, String warned) {
    }

    public record Page(Instant now, String clock, long run, int tonight, int later, int fine, List<Row> rows) {
    }

    public record Line(String name, String saved, String held, boolean differs) {
    }

    public record TraceLine(long id, String at, TraceRow.Side side, String text) {
    }

    public record Form(long basedOn, String wake, Set<DayOfWeek> days, boolean on, String zone, String deviceWake, boolean deviceOn) {
    }

    @JsonInclude(JsonInclude.Include.ALWAYS)
    public record Detail(Row row, long savedRevision, long heldRevision, List<Line> lines, Desired message, String after,
                         List<String> notes, Merge merge, List<TraceLine> trace, Form form, DeviceRig.Fault fault) {
    }

    record Prediction(String id, Routine saved, Held held, Instant now) {
    }

    private final Store store;
    private final Desk desk;
    private final DeviceRig rig;

    Board(Store store, Desk desk, DeviceRig rig) {
        this.store = store;
        this.desk = desk;
        this.rig = rig;
    }

    @Transactional(readOnly = true)
    public Page page() {
        WorldRow world = store.world();
        Map<String, RoutineRow> saved = store.savedRoutines();
        Map<String, DeliveryRow> deliveries = store.deliveries();
        List<Row> rows = store.devices().stream()
                .map(d -> row(d, saved.get(d.id).routine(), deliveries.get(d.id), world.now))
                .sorted(Comparator.comparing(Row::group).thenComparing(Row::deadline, Comparator.nullsLast(Comparator.naturalOrder())).thenComparing(Row::id))
                .toList();
        return new Page(world.now, clock(world.now), world.run, count(rows, Group.TONIGHT), count(rows, Group.LATER), count(rows, Group.FINE), rows);
    }

    private static int count(List<Row> rows, Group g) {
        return (int) rows.stream().filter(r -> r.group() == g).count();
    }

    private static String clock(Instant now) {
        return java.time.format.DateTimeFormatter.ofPattern("EEEE d MMMM yyyy, HH:mm", java.util.Locale.ENGLISH).format(now.atZone(OFFICE)) + " Pacific";
    }

    private static Row row(DeviceRow d, Routine saved, DeliveryRow delivery, Instant now) {
        Situation s = Desk.situation(d, saved, now);
        RepairPlan plan = RepairPlan.of(s);
        Verdict v = plan.before();
        ZoneId zone = saved.zone();
        Group group = Group.FINE;
        if (!v.right() || d.bothChanged()) {
            group = v.deadline() != null && !v.deadline().isAfter(now.plus(TONIGHT)) ? Group.TONIGHT : Group.LATER;
        }
        return new Row(d.id, d.room, d.firmware, zone.getId(), d.online, group, v.kind(), Words.outcome(v, zone),
                Words.why(s, plan, d.lastSeen), plan.cause(), plan.action(), v.wanted(), v.actual(), v.deadline(),
                v.wanted() == null ? null : Words.time(v.wanted(), zone), v.actual() == null ? null : Words.time(v.actual(), zone),
                delivery == null ? null : delivery.state.name(), d.warned);
    }

    @Transactional(readOnly = true)
    public Detail detail(String id) {
        DeviceRow d = store.device(id);
        Instant now = store.world().now;
        Routine saved = store.routine(id, d.savedRevision).routine();
        Held held = d.held();
        RepairPlan plan = RepairPlan.of(Desk.situation(d, saved, now));
        List<Line> lines = List.of(
                line("Revision", String.valueOf(d.savedRevision), String.valueOf(held.revision())),
                line("Alarm", saved.on() ? "on" : "off", held.on() ? "on" : "off"),
                line("Wake time", saved.wake().toString(), held.wake().toString()),
                line("Days", Merge.days(saved.days()), Merge.days(held.days())),
                new Line("Clock", saved.zone().getId(), Words.clock(held), clockDiffers(saved, held, plan)));
        List<TraceLine> trace = store.trace(id).stream()
                .map(t -> new TraceLine(t.id, RepairPlan.at(t.at, saved.zone()), t.side, t.text)).toList();
        return new Detail(row(d, saved, store.delivery(id), now), d.savedRevision, held.revision(), lines, plan.message(),
                plan.after() == null ? null : Words.outcome(plan.after(), saved.zone()), plan.notes(),
                d.bothChanged() ? desk.merge(d) : null, trace,
                new Form(d.savedRevision, saved.wake().toString(), saved.days(), saved.on(), saved.zone().getId(), held.wake().toString(), held.on()),
                rig.fault(id));
    }

    private static boolean clockDiffers(Routine saved, Held held, RepairPlan plan) {
        if (!held.fixedOffset()) {
            return !held.zone().equals(saved.zone());
        }
        return plan.message() != null && !held.utcOffsetMinutes().equals(plan.message().utcOffsetMinutes());
    }

    private static Line line(String name, String saved, String held) {
        return new Line(name, saved, held, !saved.equals(held));
    }

    @Transactional(readOnly = true)
    List<Prediction> predictions() {
        Instant now = store.world().now;
        Map<String, RoutineRow> saved = store.savedRoutines();
        return store.devices().stream().map(d -> new Prediction(d.id, saved.get(d.id).routine(), d.held(), now)).toList();
    }
}
