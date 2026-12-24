package drift.cloud;

import drift.cloud.DeliveryRow.State;
import drift.cloud.RoutineRow.Source;
import drift.cloud.TraceRow.Side;
import drift.link.Presence;
import drift.link.Report;
import drift.rig.DeviceRig;
import drift.rule.Desired;
import drift.rule.Merge;
import drift.rule.RepairPlan;
import drift.rule.Routine;
import drift.rule.Situation;
import drift.rule.Verdict;
import drift.rule.Words;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.time.Instant;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;

/** The cloud side: what was saved, what each device reported, and the work of bringing the two together. */
@Service
public class Desk {
    private static final long MOST_REVISIONS = 500;

    public enum Choice { SAFE, PHONE, DEVICE }

    public record Outgoing(long run, Desired message) {
    }

    public record RepairAll(int sent, int warned, int toDecide, int waiting) {
    }

    private final Store store;
    private final long retryMillis;
    private final int maxTries;

    Desk(Store store, @Value("${desk.retry-millis}") long retryMillis, @Value("${desk.max-tries}") int maxTries) {
        this.store = store;
        this.retryMillis = retryMillis;
        this.maxTries = maxTries;
    }

    // --- what visitors do ---

    @Transactional
    public void savePhoneEdit(String id, long basedOn, Routine routine) {
        DeviceRow d = store.lock(id);
        if (basedOn != d.savedRevision) {
            throw new Refused("Somebody saved revision " + d.savedRevision + " while you were editing revision " + basedOn + ". Look at it and try again.");
        }
        if (routine.equals(store.routine(id, d.savedRevision).routine())) {
            throw new Refused("That is what is saved already.");
        }
        saveRevision(d, routine, Source.PHONE);
        if (!d.bothChanged()) {
            queue(d, 0);
        }
    }

    @Transactional
    public RepairPlan.Action repair(String id) {
        return repair(store.lock(id), 0);
    }

    @Transactional
    public RepairAll repairAll() {
        Map<String, RoutineRow> saved = store.savedRoutines();
        Instant now = store.world().now;
        Map<String, Instant> deadlines = new LinkedHashMap<>();
        for (DeviceRow d : store.devices()) {
            RepairPlan plan = RepairPlan.of(situation(d, saved.get(d.id).routine(), now));
            if (plan.action() != RepairPlan.Action.NOTHING) {
                Instant deadline = plan.before().deadline();
                deadlines.put(d.id, plan.before().right() || deadline == null ? Instant.MAX : deadline);
            }
        }
        // Soonest ring first. Locks are taken by id, so two visitors pressing at once cannot deadlock.
        List<String> order = deadlines.keySet().stream()
                .sorted(Comparator.comparing((String id) -> deadlines.get(id)).thenComparing(id -> id)).toList();
        int[] count = new int[RepairPlan.Action.values().length];
        for (String id : deadlines.keySet()) {
            count[repair(store.lock(id), order.indexOf(id) * 60L).ordinal()]++;
        }
        return new RepairAll(count[RepairPlan.Action.SEND.ordinal()], count[RepairPlan.Action.WARN.ordinal()],
                count[RepairPlan.Action.DECIDE.ordinal()], count[RepairPlan.Action.WAIT.ordinal()]);
    }

    private RepairPlan.Action repair(DeviceRow d, long delayMillis) {
        Situation s = situation(d);
        RepairPlan plan = RepairPlan.of(s);
        switch (plan.action()) {
            case SEND -> queue(d, delayMillis);
            case WARN -> {
                warn(d, plan.before(), s.saved());
                park(d);
            }
            default -> {
            }
        }
        return plan.action();
    }

    @Transactional
    public void resolve(String id, Choice choice) {
        DeviceRow d = store.lock(id);
        if (!d.bothChanged()) {
            throw new Refused("There is nothing left to decide for " + id + ". Somebody may have been faster.");
        }
        Routine phone = store.routine(id, d.savedRevision).routine();
        Routine result = switch (choice) {
            case PHONE -> phone;
            case DEVICE -> d.edited(phone);
            case SAFE -> merge(d).result();
        };
        d.clearEdit();
        saveRevision(d, result, Source.MERGE);
        queue(d, 0);
    }

    // --- what devices say ---

    @Transactional
    public void onPresence(long run, String id, Presence p) {
        DeviceRow d = store.lock(id);
        if (run != store.world().run) {
            return;
        }
        d.online = p.online();
        d.lastSeen = store.world().now;
        note(d, Side.DEVICE, p.online() ? "Back online." : "Connection lost.");
    }

    @Transactional
    public void onReport(long run, String id, Report report) {
        DeviceRow d = store.lock(id);
        if (run != store.world().run || report.seq() <= d.reportSeq) {
            return;
        }
        d.reportSeq = report.seq();
        d.online = true;
        d.held(report.held());
        d.lastSeen = store.world().now;
        note(d, Side.DEVICE, heard(report));
        if (report.localEdit()) {
            onLocalEdit(d, report);
        } else {
            onPlainReport(d);
        }
    }

    private void onPlainReport(DeviceRow d) {
        DeliveryRow delivery = store.delivery(d.id);
        if (delivery == null || d.bothChanged()) {
            return;
        }
        Situation s = situation(d);
        if (RepairPlan.settled(s)) {
            if (delivery.state != State.CONFIRMED) {
                delivery.state = State.CONFIRMED;
                note(d, Side.CLOUD, "Confirmed by the device's own report: " + Words.outcome(Verdict.of(s.saved(), s.held(), s.now()), s.saved().zone()) + ".");
            }
            if (d.warned != null) {
                d.warned = null;
                note(d, Side.PHONE, "Customer told that the alarm is right again.");
            }
        } else if (delivery.state == State.CONFIRMED) {
            note(d, Side.CLOUD, "This was confirmed and is wrong again. Sending once more.");
            delivery.state = State.QUEUED;
            delivery.nextTryMillis = 0;
        } else if (delivery.state == State.WAITING) {
            queue(d, 0);
        }
    }

    private void onLocalEdit(DeviceRow d, Report report) {
        long base = report.held().revision();
        Routine saved = store.routine(d.id, d.savedRevision).routine();
        Routine edited = new Routine(report.held().wake(), saved.days(), report.held().on(), saved.zone());
        if (!store.phoneChangedSince(d.id, base) || edited.equals(saved)) {
            if (!edited.equals(saved)) {
                saveRevision(d, edited, Source.DEVICE);
            }
            d.clearEdit();
            queue(d, 0);
            return;
        }
        d.editBase = base;
        d.editWake = report.held().wake();
        d.editOn = report.held().on();
        DeliveryRow delivery = store.delivery(d.id);
        if (delivery != null) {
            store.remove(delivery);
        }
        note(d, Side.CLOUD, "The phone changed revision " + base + " too. Nothing is sent until somebody decides.");
    }

    private static String heard(Report r) {
        String holds = "revision " + r.held().revision() + ", "
                + Words.describe(new Routine(r.held().wake(), r.held().days(), r.held().on(), r.held().clock())) + ", " + Words.clock(r.held());
        return switch (r.event()) {
            case APPLIED -> "Now holds " + holds + ".";
            case IGNORED_OLD -> "Ignored an older message. Still holds " + holds + ".";
            case BUTTON -> "Changed with its own buttons. Holds " + holds + ".";
            case RECONNECTED -> "Reports " + (r.localEdit() ? "a change made with its buttons on " : "") + holds + ".";
        };
    }

    // --- the outbox ---

    @Transactional(readOnly = true)
    public List<String> due(long millis) {
        return store.due(millis);
    }

    @Transactional(readOnly = true)
    public boolean busy() {
        return store.activeDeliveries() > 0;
    }

    /** Decides afresh on every try. The message is published by the caller, after this transaction has committed. */
    @Transactional
    public Optional<Outgoing> nextTry(String id, long millis) {
        DeviceRow d = store.lock(id);
        DeliveryRow delivery = store.delivery(id);
        if (delivery == null || !delivery.active() || delivery.nextTryMillis > millis) {
            return Optional.empty();
        }
        Situation s = situation(d);
        RepairPlan plan = RepairPlan.of(s);
        switch (plan.action()) {
            case NOTHING -> {
                delivery.state = State.CONFIRMED;
                return Optional.empty();
            }
            case WARN, WAIT, DECIDE -> {
                delivery.state = State.WAITING;
                note(d, Side.CLOUD, plan.action() == RepairPlan.Action.WAIT ? plan.notes().getFirst()
                        : "The device is offline. The change goes out when it comes back.");
                return Optional.empty();
            }
            case SEND -> {
            }
        }
        if (delivery.tries >= maxTries) {
            delivery.state = State.WAITING;
            note(d, Side.CLOUD, "No answer after " + maxTries + " tries. Stopped.");
            if (!plan.before().right()) {
                warn(d, plan.before(), s.saved());
            }
            return Optional.empty();
        }
        delivery.tries++;
        delivery.state = State.SENT;
        delivery.nextTryMillis = millis + retryMillis * delivery.tries;
        note(d, Side.CLOUD, "Try " + delivery.tries + ": sent revision " + d.savedRevision + ", " + Words.describe(s.saved())
                + (plan.message().utcOffsetMinutes() == null ? "" : ", " + Words.clock(s.held().apply(plan.message()))) + ".");
        return Optional.of(new Outgoing(store.world().run, plan.message()));
    }

    // --- shared steps ---

    private void queue(DeviceRow d, long delayMillis) {
        DeliveryRow delivery = store.delivery(d.id);
        if (delivery == null) {
            delivery = new DeliveryRow();
            delivery.deviceId = d.id;
            store.save(delivery);
        }
        delivery.state = State.QUEUED;
        delivery.tries = 0;
        delivery.nextTryMillis = System.currentTimeMillis() + delayMillis;
    }

    private void park(DeviceRow d) {
        queue(d, 0);
        store.delivery(d.id).state = State.WAITING;
    }

    private void warn(DeviceRow d, Verdict v, Routine saved) {
        String text = Words.customerWarning(v, saved.zone());
        if (!text.equals(d.warned)) {
            d.warned = text;
            note(d, Side.PHONE, "Customer warned: \"" + text + "\"");
        }
    }

    private void saveRevision(DeviceRow d, Routine r, Source source) {
        if (d.savedRevision >= MOST_REVISIONS) {
            throw new Refused("This sample device has been changed very often. Press Reset sample data.");
        }
        d.savedRevision++;
        store.save(new RoutineRow(d.id, d.savedRevision, r, source, store.world().now));
        note(d, source == Source.DEVICE ? Side.DEVICE : source == Source.PHONE ? Side.PHONE : Side.CLOUD,
                "Saved as revision " + d.savedRevision + ": " + Words.describe(r) + ", " + r.zone() + ".");
        if (source == Source.PHONE && d.warned != null) {
            warn(d, Verdict.of(r, d.held(), store.world().now), r);
        }
    }

    private void note(DeviceRow d, Side side, String text) {
        store.note(new TraceRow(d.id, store.world().now, side, text));
    }

    Merge merge(DeviceRow d) {
        Routine base = store.routine(d.id, d.editBase).routine();
        return Merge.safe(base, store.routine(d.id, d.savedRevision).routine(), d.edited(base), store.world().now);
    }

    private Situation situation(DeviceRow d) {
        return situation(d, store.routine(d.id, d.savedRevision).routine(), store.world().now);
    }

    static Situation situation(DeviceRow d, Routine saved, Instant now) {
        return new Situation(saved, d.savedRevision, d.held(), d.highestReported, d.online, now, d.bothChanged());
    }

    // --- the demo's clock and data ---

    @Transactional
    public Instant now() {
        return store.world().now;
    }

    @Transactional
    public void morning(Instant to) {
        store.world().now = to;
        for (DeviceRow d : store.devices()) {
            store.lock(d.id).warned = null;
        }
    }

    record Loaded(long run, List<DeviceRig.Setup> setups) {
    }

    @Transactional
    public Loaded load() {
        store.clear();
        WorldRow w = store.world();
        if (w == null) {
            w = new WorldRow();
            store.save(w);
        }
        w.run++;
        w.now = Sample.NOW;
        List<Sample.Entry> fleet = Sample.fleet();
        for (Sample.Entry e : fleet) {
            DeviceRow d = e.device();
            store.put(d);
            for (RoutineRow r : e.revisions()) {
                store.save(r);
                store.note(new TraceRow(d.id, r.savedAt, Side.PHONE, "Saved as revision " + r.revision + ": " + Words.describe(r.routine()) + ", " + r.zone + "."));
                if (e.published() && r.revision == d.savedRevision) {
                    store.note(new TraceRow(d.id, r.savedAt, Side.CLOUD, "Published revision " + r.revision + ". The broker accepted it, and nobody checked further."));
                    if (d.highestReported >= r.revision) {
                        store.note(new TraceRow(d.id, r.savedAt, Side.DEVICE, "Now holds revision " + r.revision + "."));
                    }
                }
            }
            store.note(new TraceRow(d.id, d.lastSeen, Side.DEVICE, "Last report: holds revision " + d.heldRevision + ", "
                    + Words.describe(new Routine(d.heldWake, Days.parse(d.heldDays), d.heldOn, d.held().clock())) + ", " + Words.clock(d.held()) + "."));
        }
        return new Loaded(w.run, fleet.stream().map(Sample.Entry::setup).toList());
    }
}
