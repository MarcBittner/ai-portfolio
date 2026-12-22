package desk;

import java.time.Instant;
import java.util.ArrayList;
import java.util.EnumSet;
import java.util.List;
import java.util.Set;
import org.springframework.boot.context.event.ApplicationReadyEvent;
import org.springframework.context.event.EventListener;
import org.springframework.http.HttpStatus;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.server.ResponseStatusException;

@Service
class DeskService {
    static final int MAX_APPLICANTS = 60;

    private final Applicants applicants;
    private final Resolutions resolutions;
    private final Routings routings;
    private final Outbox outbox;
    private final LegacyClient legacy;

    DeskService(Applicants applicants, Resolutions resolutions, Routings routings, Outbox outbox, LegacyClient legacy) {
        this.applicants = applicants;
        this.resolutions = resolutions;
        this.routings = routings;
        this.outbox = outbox;
        this.legacy = legacy;
    }

    @EventListener(ApplicationReadyEvent.class)
    @Transactional
    public void reset() {
        outbox.deleteAllInBatch();
        resolutions.deleteAllInBatch();
        applicants.deleteAllInBatch();
        routings.deleteAllInBatch();
        routings.save(new Routing());
        applicants.saveAll(SampleData.applicants());
    }

    @Transactional(readOnly = true)
    public Views.State state() {
        Set<Area> fixed = fixed();
        List<Views.Row> rows = new ArrayList<>();
        for (Applicant a : applicants.findAll()) {
            Decision old = legacy.determine(a.facts());
            Decision now = EligibilityRules.decide(a.facts(), fixed);
            Area area = old.group() == now.group() ? null : cause(a.facts(), fixed, now);
            rows.add(new Views.Row(a.id, a.name, old.label(), old.group(), now.label(), now.group(), now.reason(), area));
        }
        List<Views.Difference> differences = new ArrayList<>();
        for (Area area : Area.values()) {
            var names = rows.stream().filter(r -> r.area() == area).map(Views.Row::name).toList();
            var done = resolutions.findById(area).orElse(null);
            if (names.isEmpty() && done == null) continue;
            differences.add(new Views.Difference(area, area.title, area.policy, area.finding, area.newServiceWrong,
                    names.size(), names.stream().limit(3).toList(), done != null, done == null ? null : done.note));
        }
        Routing routing = routing();
        int matching = (int) rows.stream().filter(r -> r.area() == null).count();
        int open = (int) differences.stream().filter(d -> !d.resolved()).count();
        var events = outbox.findTop8ByOrderByIdDesc().stream()
                .map(e -> new Views.Event(e.id, e.summary, e.status.name(), e.attempts)).toList();
        return new Views.State(rows.size(), matching, open, routing.newService, routing.downstreamUp,
                differences, rows, events);
    }

    @Transactional
    public void resolve(Area area, boolean fixNewService, String note) {
        if (fixNewService != area.newServiceWrong) {
            throw conflict(area.newServiceWrong
                    ? "The policy says the new service is wrong here. Correct the new service."
                    : "The policy says the legacy engine is wrong here. Keep the new behaviour.");
        }
        if (!fixNewService && (note == null || note.isBlank())) {
            throw conflict("Write why the legacy result is wrong before you accept the difference.");
        }
        resolutions.save(new Resolution(area, fixNewService,
                fixNewService ? "New service corrected" : "Accepted as a legacy defect: " + note.strip()));
    }

    @Transactional
    public void route(boolean toNewService) {
        if (toNewService && state().open() > 0) {
            throw conflict("Resolve every difference before the new service takes live decisions.");
        }
        routing().newService = toNewService;
    }

    @Transactional
    public Decision enroll(String name, Facts facts) {
        if (applicants.count() >= MAX_APPLICANTS) throw conflict("The sample is full. Press Reset sample data.");
        Applicant a = applicants.save(new Applicant(name.strip(), facts));
        boolean modern = routing().newService;
        Decision d = modern ? EligibilityRules.decide(facts, fixed()) : legacy.determine(facts);
        outbox.save(new OutboxEvent("enrollment-" + a.id,
                a.name + ": " + d.label() + " (decided by " + (modern ? "new service" : "legacy engine") + ")"));
        return d;
    }

    @Transactional
    public void downstream(boolean up) {
        routing().downstreamUp = up;
    }

    @Transactional
    public void replayParked() {
        outbox.findByStatus(OutboxEvent.Status.PARKED).forEach(e -> e.replay(Instant.now()));
    }

    @Scheduled(fixedDelay = 500)
    @Transactional
    public void deliver() {
        Instant now = Instant.now();
        var due = outbox.findByStatusAndNextAttemptLessThanEqual(OutboxEvent.Status.PENDING, now);
        if (due.isEmpty()) return;
        boolean up = routing().downstreamUp;
        due.forEach(e -> e.attempt(up, now));
    }

    private Set<Area> fixed() {
        Set<Area> fixed = EnumSet.noneOf(Area.class);
        resolutions.findAll().stream().filter(r -> r.fixedNewService).forEach(r -> fixed.add(r.area));
        return fixed;
    }

    /** The first rule that, on its own, explains why the two engines disagree. */
    private static Area cause(Facts f, Set<Area> fixed, Decision now) {
        for (Area area : new Area[] {Area.RATING_50, Area.COMBAT_WINDOW}) {
            if (!fixed.contains(area)) {
                Set<Area> with = EnumSet.copyOf(fixed.isEmpty() ? EnumSet.noneOf(Area.class) : fixed);
                with.add(area);
                if (EligibilityRules.decide(f, with).group() != now.group()) return area;
            }
        }
        return Area.DEPENDENTS;
    }

    private Routing routing() {
        return routings.findById(Routing.ONLY).orElseThrow();
    }

    private static ResponseStatusException conflict(String message) {
        return new ResponseStatusException(HttpStatus.CONFLICT, message);
    }
}
