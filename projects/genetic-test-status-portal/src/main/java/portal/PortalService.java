package portal;

import java.time.Clock;
import java.time.DayOfWeek;
import java.time.LocalDate;
import java.time.MonthDay;
import java.time.format.DateTimeFormatter;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Locale;
import java.util.Set;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.server.ResponseStatusException;

@Service
@Transactional
public class PortalService {
    private final Orders orders;
    private final LabEvents events;
    private final Messages messages;
    private final AccessLog accessLog;
    private final Clock clock;

    PortalService(Orders orders, LabEvents events, Messages messages, AccessLog accessLog, Clock clock) {
        this.orders = orders;
        this.events = events;
        this.messages = messages;
        this.accessLog = accessLog;
        this.clock = clock;
    }

    public void reset() {
        events.deleteAllInBatch();
        messages.deleteAllInBatch();
        accessLog.deleteAllInBatch();
        orders.deleteAllInBatch();
        LocalDate today = today();
        TestOrder maya = new TestOrder(1, "Maya", "Okafor", "Hereditary cancer risk panel", "Lakeside Women's Clinic", Stage.KIT_SENT, today);
        maya.redrawNeeded = true;
        maya.sampleNo = 2;
        orders.saveAll(List.of(
                maya,
                new TestOrder(2, "Daniel", "Reyes", "Carrier screening", "Harbor Family Medicine", Stage.IN_LAB, today),
                new TestOrder(3, "Priya", "Natarajan", "Prenatal cell-free DNA screen", "Elm Street Obstetrics", Stage.RESULTS_READY, today),
                new TestOrder(4, "Tom", "Lindqvist", "Kidney gene panel", "Northgate Renal Group", Stage.ORDERED, today)));
        messages.save(new Message(1, NOTICE, clock.instant()));
        messages.save(new Message(3, NOTICE, clock.instant()));
    }

    private static final Set<MonthDay> CLOSED = Set.of(
            MonthDay.of(1, 1), MonthDay.of(7, 4), MonthDay.of(12, 24), MonthDay.of(12, 25), MonthDay.of(12, 31));

    static final String NOTICE = "There is an update on your test. Sign in to see it.";

    @Transactional(readOnly = true)
    public List<Views.Summary> worklist() {
        return orders.findAll().stream()
                .sorted((a, b) -> Long.compare(a.id, b.id))
                .map(o -> new Views.Summary(o.id, o.firstName, o.lastName, o.testName, o.stage.label, needs(o)))
                .toList();
    }

    public Views.PatientView patientView(long id) {
        TestOrder o = find(id);
        log(o, "Patient", "Viewed test status");
        return toPatientView(o);
    }

    public Views.CareView careView(long id) {
        TestOrder o = find(id);
        log(o, "Care team", "Opened order record");
        return new Views.CareView(o.id, o.firstName + " " + o.lastName, o.testName, o.stage.label, o.sampleNo, needs(o),
                events.findByOrderIdOrderByReceivedAtDesc(id).stream()
                        .map(e -> new Views.EventLine(e.eventId, e.type, e.sampleNo, e.outcome, e.receivedAt)).toList(),
                messages.findByOrderIdOrderByIdDesc(id).stream()
                        .map(m -> new Views.MessageLine(m.body, m.sentAt != null)).toList(),
                accessLog.findTop8ByOrderIdOrderByIdDesc(id).stream()
                        .map(a -> new Views.AccessLine(a.actor, a.action, a.happenedAt)).toList());
    }

    public Views.EventResult receive(long id, Views.EventRequest r) {
        if (r.eventId() == null || r.eventId().isBlank() || r.type() == null || r.sampleNo() == null) {
            throw new ResponseStatusException(HttpStatus.UNPROCESSABLE_ENTITY, "eventId, type and sampleNo are required");
        }
        TestOrder o = find(id);
        if (events.existsById(r.eventId())) return new Views.EventResult("duplicate");
        String outcome = o.apply(r.type(), r.sampleNo(), today()).name().toLowerCase(Locale.ROOT);
        events.save(new LabEvent(r.eventId(), id, r.type(), r.sampleNo(), outcome, clock.instant()));
        if (outcome.equals("applied")) messages.save(new Message(id, NOTICE, clock.instant()));
        return new Views.EventResult(outcome);
    }

    public Views.PatientView bookRedraw(long id, String slot) {
        TestOrder o = find(id);
        check(o.redrawNeeded && o.redrawSlot == null, slot, redrawSlots());
        o.redrawSlot = slot;
        log(o, "Patient", "Booked a new blood draw");
        return toPatientView(o);
    }

    public Views.PatientView bookCounselor(long id, String slot) {
        TestOrder o = find(id);
        check(o.stage == Stage.RESULTS_READY && o.counselorSlot == null, slot, counselorSlots());
        o.counselorSlot = slot;
        log(o, "Patient", "Booked a genetic counselor call");
        return toPatientView(o);
    }

    private static void check(boolean open, String slot, List<String> offered) {
        if (!open) throw new ResponseStatusException(HttpStatus.CONFLICT, "There is nothing to book on this order");
        if (!offered.contains(slot)) throw new ResponseStatusException(HttpStatus.UNPROCESSABLE_ENTITY, "That time is not offered");
    }

    private Views.PatientView toPatientView(TestOrder o) {
        List<Views.Step> steps = Arrays.stream(Stage.values())
                .map(s -> new Views.Step(s.label, s.ordinal() <= o.stage.ordinal(), s == o.stage)).toList();
        String headline;
        String detail;
        String action = null;
        List<String> slots = new ArrayList<>();
        String booked = null;
        if (o.redrawNeeded) {
            headline = "We need a new blood sample";
            detail = "The lab could not use the last tube. This happens sometimes and says nothing about your health or your results.";
            if (o.redrawSlot == null) {
                action = "redraw";
                slots = redrawSlots();
            } else {
                booked = "Your new blood draw is booked for " + o.redrawSlot + ".";
            }
        } else {
            headline = switch (o.stage) {
                case ORDERED -> "Your test is ordered";
                case KIT_SENT -> "Your collection kit is on its way";
                case SAMPLE_RECEIVED -> "The lab has your sample";
                case IN_LAB -> "Your sample is being analyzed";
                case RESULTS_READY -> "Your results are ready";
            };
            detail = switch (o.stage) {
                case ORDERED -> "Your clinic sent the order. We will mail your kit next.";
                case KIT_SENT -> "Give your sample as the kit describes. We will tell you when it arrives.";
                case SAMPLE_RECEIVED, IN_LAB -> "You do not need to do anything. We will message you when this changes.";
                case RESULTS_READY -> "A genetic counselor can walk you through what they mean, at no extra cost.";
            };
            if (o.stage == Stage.RESULTS_READY) {
                if (o.counselorSlot == null) {
                    action = "counselor";
                    slots = counselorSlots();
                } else {
                    booked = "Your counselor will call on " + o.counselorSlot + ".";
                }
            }
        }
        boolean dated = !o.redrawNeeded && o.stage != Stage.RESULTS_READY;
        return new Views.PatientView(o.id, o.firstName, o.testName, o.clinic, headline, detail, steps,
                dated ? o.expectedFrom : null, dated ? o.expectedTo : null, action, slots, booked);
    }

    private static String needs(TestOrder o) {
        if (o.redrawNeeded) return o.redrawSlot == null ? "Redraw not booked" : "Redraw booked";
        if (o.stage == Stage.RESULTS_READY) return o.counselorSlot == null ? "Counseling not booked" : "Counseling booked";
        return "";
    }

    private List<String> redrawSlots() {
        return slots("9:00 AM", "12:30 PM", "4:15 PM");
    }

    private List<String> counselorSlots() {
        return slots("10:00 AM", "1:00 PM", "5:30 PM");
    }

    private List<String> slots(String... times) {
        DateTimeFormatter day = DateTimeFormatter.ofPattern("EEE, MMM d", Locale.US);
        List<String> out = new ArrayList<>();
        LocalDate d = today();
        for (String time : times) {
            do d = d.plusDays(1);
            while (d.getDayOfWeek() == DayOfWeek.SATURDAY || d.getDayOfWeek() == DayOfWeek.SUNDAY || CLOSED.contains(MonthDay.from(d)));
            out.add(d.format(day) + " at " + time);
        }
        return out;
    }

    private LocalDate today() {
        return LocalDate.now(clock);
    }

    private TestOrder find(long id) {
        return orders.findById(id).orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "No such order"));
    }

    private void log(TestOrder o, String actor, String action) {
        accessLog.save(new AccessEntry(o.id, actor, action, clock.instant()));
    }
}
