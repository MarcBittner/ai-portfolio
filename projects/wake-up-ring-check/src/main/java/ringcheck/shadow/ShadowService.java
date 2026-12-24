package ringcheck.shadow;

import java.time.Duration;
import java.time.Instant;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.EnumSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.function.Function;
import java.util.stream.Collectors;
import java.util.stream.Stream;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import ringcheck.core.Alarm;
import ringcheck.core.Causes;
import ringcheck.core.Document;
import ringcheck.core.Firmware;
import ringcheck.core.Held;
import ringcheck.core.Night;
import ringcheck.core.Outcome;
import ringcheck.core.Planner;
import ringcheck.core.Planner.Plan;
import ringcheck.core.Planner.Situation;
import ringcheck.core.Repair;
import ringcheck.core.RingAt;
import ringcheck.core.Wish;
import ringcheck.shadow.Delivery.Status;
import ringcheck.shadow.NightView.Line;
import ringcheck.shadow.NightView.Ring;
import ringcheck.shadow.NightView.Row;
import ringcheck.shadow.NightView.State;

@Service
public class ShadowService {
    static final int ATTEMPTS = 3;
    static final Duration ANSWER_WITHIN = Duration.ofMillis(1500);
    private static final Duration NEAR = Duration.ofMinutes(2);
    private static final Logger log = LoggerFactory.getLogger(ShadowService.class);

    private final Things things;
    private final Deliveries deliveries;
    private final PhoneAlerts alerts;
    private final ThingEvents events;
    private final Messages messages;
    private final ApplicationEventPublisher outbox;

    ShadowService(Things things, Deliveries deliveries, PhoneAlerts alerts, ThingEvents events, Messages messages,
                  ApplicationEventPublisher outbox) {
        this.things = things;
        this.deliveries = deliveries;
        this.alerts = alerts;
        this.events = events;
        this.messages = messages;
        this.outbox = outbox;
    }

    // What the screen reads

    @Transactional(readOnly = true)
    public NightView night(LocalDate evening) {
        Night night = Night.of(evening);
        List<Delivery> notStored = deliveries.findByStatus(Status.NOT_STORED);
        Map<String, Delivery> newest = deliveries.newest().stream().collect(Collectors.toMap(d -> d.thing, Function.identity()));
        Map<String, List<PhoneAlert>> armed = alerts.findByStatus(PhoneAlert.Status.ARMED).stream().collect(Collectors.groupingBy(a -> a.thing));
        List<Row> rows = things.withAlarms().stream()
                .map(t -> row(t, night, notStored, newest.get(t.name), armed.getOrDefault(t.name, List.of()))).toList();

        return new NightView(new NightView.Summary(
                count(rows, r -> r.state() != State.NOTHING_DUE),
                count(rows, r -> r.state() == State.WRONG),
                count(rows, r -> r.state() == State.COVERED),
                count(rows, r -> r.state() == State.WRONG && r.docVersion() == r.heldVersion()),
                count(rows, r -> (r.state() == State.RIGHT || r.state() == State.NOTHING_DUE) && r.docVersion() != r.heldVersion()),
                count(rows, r -> r.delivery() != null && r.delivery().status().equals(Status.WAITING.name()))), rows);
    }

    @Transactional(readOnly = true)
    public List<Map<String, Object>> events(String name) {
        if (!things.existsById(name)) throw missing(name);
        return events.findTop12ByThingOrderByIdDesc(name).stream().map(e -> Map.<String, Object>of("at", e.at, "text", e.text)).toList();
    }

    private Row row(Thing t, Night night, List<Delivery> notStored, Delivery newest, List<PhoneAlert> armed) {
        Wish wish = t.wish();
        Held held = held(t);
        List<Outcome> outcomes = night.judge(wish, held);
        List<Ring> rings = outcomes.stream().map(o -> Ring.of(o, wish.zone(), o.wrong() && covered(o, armed))).toList();
        State state = outcomes.isEmpty() ? State.NOTHING_DUE
                : outcomes.stream().noneMatch(Outcome::wrong) ? State.RIGHT
                : outcomes.stream().filter(Outcome::wrong).allMatch(o -> covered(o, armed)) ? State.COVERED : State.WRONG;
        Plan plan = Planner.plan(situation(t, wish, held, notStored, newest), night);
        return new Row(t.name, t.place, t.zone, held.firmware(), t.online, t.phonePush, t.docVersion, held.version(), state, rings,
                Causes.of(wish, held, t.docVersion, outcomes), wish.alarms(), compare(messages.readDelta(t.docJson), held), plan.options(),
                state == State.COVERED ? null : plan.chosen(),
                newest == null ? null : new NightView.DeliveryView(newest.version, newest.kind, newest.status.name(), newest.attempts));
    }

    private static List<Line> compare(Document sent, Held held) {
        List<Line> lines = new ArrayList<>();
        lines.add(Line.of("Version", "" + sent.version(), "" + held.version()));
        Stream.concat(sent.alarms().stream(), held.alarms().stream()).map(Alarm::id).distinct().sorted().forEach(id ->
                lines.add(Line.of("Alarm " + id, words(sent.alarms(), id), words(held.alarms(), id))));
        lines.add(Line.of("Clock rule", sent.clock().words(), held.clock().words()));
        if (!sent.ringAt().isEmpty() || !held.ringAt().isEmpty()) {
            lines.add(Line.of("Exact ring times", words(sent.ringAt()), words(held.ringAt())));
        }
        lines.add(new Line("Clock error", "", held.driftSeconds() + " s", Math.abs(held.driftSeconds()) <= NEAR.toSeconds()));
        return lines;
    }

    private static String words(List<Alarm> alarms, String id) {
        return alarms.stream().filter(a -> a.id().equals(id)).map(Alarm::words).findFirst().orElse("none");
    }

    private static String words(List<RingAt> times) {
        return times.isEmpty() ? "none" : times.stream().map(r -> r.at().toString()).sorted().collect(Collectors.joining(", "));
    }

    private static int count(List<Row> rows, java.util.function.Predicate<Row> which) {
        return (int) rows.stream().filter(which).count();
    }

    // What people do

    /** version is the document version the person was looking at. */
    @Transactional
    public void repair(String name, LocalDate evening, Repair wanted, int version) {
        Thing t = locked(name);
        if (t.docVersion != version) throw changed(t);
        Plan plan = plan(t, Night.of(evening));
        if (plan.chosen() != wanted) {
            throw new Conflict("The situation of " + name + " has changed. "
                    + (plan.chosen() == null ? "There is nothing left to send." : "The repair is now: " + plan.chosen().label + "."));
        }
        carryOut(t, plan, Night.of(evening));
    }

    /** Carries out whatever repair the plan names. Returns false when there is nothing to do or an answer is still due. */
    @Transactional
    public boolean repairIfNeeded(String name, LocalDate evening) {
        Night night = Night.of(evening);
        Thing t = locked(name);
        Plan plan = plan(t, night);
        if (plan.chosen() == null || allCovered(t, night) || !deliveries.findByThingAndStatus(name, Status.WAITING).isEmpty()) return false;
        carryOut(t, plan, night);
        return true;
    }

    @Transactional(readOnly = true)
    public long onlineCount() {
        return things.countByOnlineTrue();
    }

    @Transactional(readOnly = true)
    public List<String> names() {
        return things.names();
    }

    @Transactional
    public void saveAlarms(String name, LocalDate evening, List<Alarm> alarms, int version) {
        Thing t = locked(name);
        if (t.docVersion != version) throw changed(t);
        t.setAlarms(Alarm.checked(alarms));
        Held held = held(t);
        note(t, "Customer saved " + alarms.stream().map(Alarm::words).collect(Collectors.joining("; ")) + ".");
        issue(t, Document.plain(t.docVersion + 1, t.wish(), Firmware.parse(held.firmware()), Night.of(evening).now()), Delivery.CHANGE);
        settleAlerts(t);
    }

    private void carryOut(Thing t, Plan plan, Night night) {
        if (plan.chosen() != Repair.PHONE) {
            issue(t, plan.document(), plan.chosen().name());
            return;
        }
        List<PhoneAlert> armed = alerts.findByThingAndStatus(t.name, PhoneAlert.Status.ARMED);
        for (Outcome o : night.judge(t.wish(), held(t))) {
            if (!o.wrong() || covered(o, armed)) continue;
            if (o.needsBackup()) alerts.save(new PhoneAlert(t.name, PhoneAlert.Kind.BACKUP, o.promised()));
            if (o.needsWarning()) alerts.save(new PhoneAlert(t.name, PhoneAlert.Kind.WARNING, o.actual()));
        }
        note(t, "Phone alert set for the customer.");
        log.atInfo().addKeyValue("thing", t.name).log("phone alert armed");
    }

    private void issue(Thing t, Document document, String kind) {
        deliveries.findByThingAndStatus(t.name, Status.WAITING).forEach(d -> d.status = Status.REPLACED);
        t.docVersion = document.version();
        t.docJson = messages.delta(document);
        Delivery d = deliveries.save(new Delivery(t.name, t.docVersion, kind, held(t).firmware(), t.docJson));
        if (t.online) {
            send(t, d);
        } else {
            d.status = Status.NO_ANSWER;
            note(t, "Version " + d.version + " waits in the cloud until the device connects.");
        }
    }

    private void send(Thing t, Delivery d) {
        note(t, "Cloud sent version " + d.version + (d.attempts > 1 ? ", attempt " + d.attempts : "") + ".");
        outbox.publishEvent(new Bridge.Outgoing(t.name, Topics.DELTA, d.docJson));
    }

    // What devices do

    @Transactional
    public void presence(String name, long session, boolean online) {
        Thing t = locked(name);
        if (session < t.session) return;
        t.session = session;
        if (t.online != online) note(t, online ? "Device connected." : "Device connection lost.");
        t.online = online;
    }

    @Transactional(readOnly = true)
    public void asked(String name) {
        outbox.publishEvent(new Bridge.Outgoing(name, Topics.GOT, things.findById(name).orElseThrow(() -> missing(name)).docJson));
    }

    @Transactional
    public void reported(String name, long session, Held held) {
        Thing t = locked(name);
        if (session < t.session) return;
        t.session = session;
        t.reportedJson = messages.write(held);
        for (Delivery d : deliveries.findByThingAndVersion(name, held.version())) {
            if (d.status != Status.WAITING && d.status != Status.NO_ANSWER) continue;
            d.status = held.carries(messages.readDelta(d.docJson)) ? Status.ARRIVED : Status.NOT_STORED;
            note(t, "Device confirmed version " + d.version + (d.status == Status.ARRIVED ? "." : ", but its content is not what was sent."));
            log.atInfo().addKeyValue("thing", name).addKeyValue("version", d.version).addKeyValue("attempts", d.attempts)
                    .addKeyValue("firmware", d.firmware).addKeyValue("outcome", d.status).log("delivery settled");
        }
        settleAlerts(t);
    }

    /** Called in a loop: sends again what was not answered, and gives up after the last attempt. */
    @Transactional
    public void chase(String name) {
        Thing t = locked(name);
        for (Delivery d : deliveries.findByThingAndStatus(name, Status.WAITING)) {
            if (d.sentAt.isAfter(Instant.now().minus(ANSWER_WITHIN))) continue;
            if (d.attempts >= ATTEMPTS || !t.online) {
                d.status = Status.NO_ANSWER;
                note(t, "No answer to version " + d.version + " after " + d.attempts + (d.attempts == 1 ? " attempt." : " attempts."));
                log.atWarn().addKeyValue("thing", name).addKeyValue("version", d.version).log("no answer");
            } else {
                d.attempts++;
                d.sentAt = Instant.now();
                send(t, d);
            }
        }
    }

    @Transactional(readOnly = true)
    public Set<String> thingsToChase() {
        return deliveries.overdue(Instant.now().minus(ANSWER_WITHIN)).stream().map(d -> d.thing).collect(Collectors.toSet());
    }

    /**
     * An alert that is no longer needed would wake the customer twice, or at a time they gave up. So every report and every
     * change by the customer checks the alerts that are still armed.
     */
    private void settleAlerts(Thing t) {
        Held held = held(t);
        for (PhoneAlert a : alerts.findByThingAndStatus(t.name, PhoneAlert.Status.ARMED)) {
            boolean wanted = !Night.promised(t.wish(), a.ringAt.minus(NEAR), a.ringAt.plus(NEAR)).isEmpty();
            boolean rings = !Night.actual(held, a.ringAt.minus(NEAR), a.ringAt.plus(NEAR)).isEmpty();
            boolean needed = a.kind == PhoneAlert.Kind.BACKUP ? wanted && !rings : rings && !wanted;
            if (needed) continue;
            a.status = PhoneAlert.Status.CALLED_OFF;
            note(t, a.kind == PhoneAlert.Kind.BACKUP
                    ? "Phone alert called off, " + (wanted ? "the device rings on time." : "the customer no longer wants that time.")
                    : "Phone warning called off, the device no longer rings then.");
        }
    }

    private Plan plan(Thing t, Night night) {
        Delivery newest = deliveries.findByThingAndVersion(t.name, t.docVersion).stream().reduce((a, b) -> b).orElse(null);
        return Planner.plan(situation(t, t.wish(), held(t), deliveries.findByStatus(Status.NOT_STORED), newest), night);
    }

    private Situation situation(Thing t, Wish wish, Held held, List<Delivery> notStored, Delivery newest) {
        boolean silent = newest != null && newest.version == t.docVersion && newest.status == Status.NO_ANSWER;
        Set<Repair> failed = EnumSet.noneOf(Repair.class);
        for (Delivery d : notStored) {
            if (d.kind.equals(Delivery.CHANGE)) continue;
            // Dropped ring times are a fault of the firmware, so one device speaks for all that run it.
            boolean counts = d.kind.equals(Repair.RING_TIMES.name()) ? d.firmware.equals(held.firmware()) : d.thing.equals(t.name);
            if (counts) failed.add(Repair.valueOf(d.kind));
        }
        return new Situation(wish, held, messages.readDelta(t.docJson), t.online && !silent, t.phonePush, failed);
    }

    private boolean allCovered(Thing t, Night night) {
        List<PhoneAlert> armed = alerts.findByThingAndStatus(t.name, PhoneAlert.Status.ARMED);
        return night.judge(t.wish(), held(t)).stream().filter(Outcome::wrong).allMatch(o -> covered(o, armed));
    }

    private static boolean covered(Outcome o, List<PhoneAlert> armed) {
        return (!o.needsBackup() || has(armed, PhoneAlert.Kind.BACKUP, o.promised()))
                && (!o.needsWarning() || has(armed, PhoneAlert.Kind.WARNING, o.actual()));
    }

    private static boolean has(List<PhoneAlert> armed, PhoneAlert.Kind kind, Instant at) {
        return armed.stream().anyMatch(a -> a.kind == kind && a.ringAt.equals(at));
    }

    private Held held(Thing t) {
        return messages.read(t.reportedJson, Held.class);
    }

    private Thing locked(String name) {
        return things.locked(name).orElseThrow(() -> missing(name));
    }

    private static NotFound missing(String name) {
        return new NotFound("There is no device " + name + ".");
    }

    private void note(Thing t, String text) {
        events.save(new ThingEvent(t.name, text));
    }

    private static Conflict changed(Thing t) {
        return new Conflict(t.name + " is at version " + t.docVersion + " now. Someone changed it after you opened it. The screen shows the new state.");
    }

    // Sample data

    @Transactional
    public void replaceAll(List<Seed.Sample> samples, long session) {
        things.deleteAllInBatch();
        for (Seed.Sample s : samples) {
            Thing t = new Thing(s.thing(), s.place(), s.wish().zone().getId(), s.phonePush());
            t.setAlarms(s.wish().alarms());
            t.docVersion = s.sent().version();
            t.docJson = messages.delta(s.sent());
            t.reportedJson = messages.write(s.held());
            t.session = session;
            things.save(t);
        }
    }

    @Transactional(readOnly = true)
    public Map<String, Held> allHeld() {
        return things.findAll().stream().collect(Collectors.toMap(Thing::name, this::held));
    }
}
