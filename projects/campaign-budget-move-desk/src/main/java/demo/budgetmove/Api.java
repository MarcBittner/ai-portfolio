package demo.budgetmove;

import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.function.Consumer;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RestController;

@RestController
class Api {
    private static final String ROOM = "X-Room";
    private static final String DAY = "X-Day";

    record MoveRequest(Integer from, Integer to, String amount, AdSystem.Fault fault) {}

    record PlanView(long lowerFrom, long lowerTo, long raiseFrom, long raiseNow, long raiseLater, List<Long> worstAtOnce, String knownAt) {}

    enum Until { MINUTES, MOVED, END }

    record TimeRequest(Until until, Integer minutes) {}

    record ReportRequest(Integer channel, String text) {}

    record ReportAnswer(Day.Pasted result, View view) {}

    record ChannelRequest(String name, String cap, String perHour, Integer reportLag, Integer overrunPercent) {}

    record SetupRequest(String budget, List<ChannelRequest> channels) {}

    record BurstRequest(Integer events) {}

    private final Rooms rooms;
    private final BurstTest burst = new BurstTest();

    Api(Rooms rooms) {
        this.rooms = rooms;
    }

    @GetMapping("/health")
    Map<String, Object> health() {
        return Map.of("status", "ok", "visitors", rooms.count());
    }

    @GetMapping("/api/desk")
    View desk(@RequestHeader(name = ROOM, required = false) String room) {
        return rooms.with(room, View::of);
    }

    @PostMapping("/api/moves/plan")
    PlanView plan(@RequestHeader(name = ROOM, required = false) String room, @RequestHeader(name = DAY, required = false) String day,
                  @RequestBody MoveRequest q) {
        return rooms.change(room, day, r -> {
            Day d = r.day();
            int from = channel(d, q.from());
            int to = channel(d, q.to());
            Day.Plan p = d.plan(from, to, Money.parse(q.amount(), "The move", false));
            Channel a = d.channels.get(from);
            Channel b = d.channels.get(to);
            List<Long> atOnce = d.channels.stream().map(c -> c == b ? b.setup.worstCase(p.raiseTo()) : c.worstCase()).toList();
            return new PlanView(a.confirmedCap(), p.lowerTo(), b.confirmedCap(), p.raiseNow(), p.raiseLater(), atOnce, Day.clock(p.knownAt()));
        });
    }

    @PostMapping("/api/moves")
    View move(@RequestHeader(name = ROOM, required = false) String room, @RequestHeader(name = DAY, required = false) String day,
              @RequestBody MoveRequest q) {
        return change(room, day, d -> d.start(channel(d, q.from()), channel(d, q.to()),
                Money.parse(q.amount(), "The move", false), q.fault() == null ? AdSystem.Fault.NONE : q.fault()));
    }

    @PostMapping("/api/moves/ask-again")
    View askAgain(@RequestHeader(name = ROOM, required = false) String room, @RequestHeader(name = DAY, required = false) String day) {
        return change(room, day, Day::askAgain);
    }

    @PostMapping("/api/time")
    View time(@RequestHeader(name = ROOM, required = false) String room, @RequestHeader(name = DAY, required = false) String day,
              @RequestBody TimeRequest q) {
        if (q.until() == null) throw new Refused("Say until when time should pass.");
        return change(room, day, d -> {
            if (d.now() == Day.END) throw new Refused(409, "The day is already over.");
            switch (q.until()) {
                case MOVED -> d.untilMoved();
                case END -> d.untilEnd();
                case MINUTES -> d.pass(whole(q.minutes(), "The minutes", 1, Day.END));
            }
        });
    }

    @PostMapping("/api/reports")
    ReportAnswer report(@RequestHeader(name = ROOM, required = false) String room, @RequestHeader(name = DAY, required = false) String day,
                        @RequestBody ReportRequest q) {
        return rooms.change(room, day, r -> {
            Day.Pasted result = r.day().paste(channel(r.day(), q.channel()), q.text() == null ? "" : q.text());
            return new ReportAnswer(result, View.of(r));
        });
    }

    @PostMapping("/api/setup")
    View setup(@RequestHeader(name = ROOM, required = false) String room, @RequestHeader(name = DAY, required = false) String day,
               @RequestBody SetupRequest q) {
        long budget = Money.parse(q.budget(), "The budget", false);
        if (q.channels() == null || q.channels().size() < 2 || q.channels().size() > 4) throw new Refused("Enter two to four channels.");
        Set<String> names = new HashSet<>();
        List<ChannelSetup> setups = q.channels().stream().map(c -> {
            if (c == null) throw new Refused("A channel is empty.");
            String name = c.name() == null ? "" : c.name().strip();
            if (name.isEmpty() || name.length() > 30) throw new Refused("Each channel needs a name of 1 to 30 characters.");
            if (!names.add(name.toLowerCase())) throw new Refused("Two channels are called " + name + ".");
            return new ChannelSetup(name, Money.parse(c.cap(), "The cap of " + name, false),
                    Math.max(1, Money.parse(c.perHour(), "The spend per hour of " + name, false) / 60),
                    whole(c.reportLag(), "The report delay of " + name, 1, 240),
                    whole(c.overrunPercent(), "The overrun of " + name, 0, 100));
        }).toList();
        Day next = new Day(budget, setups);
        return rooms.change(room, day, r -> {
            r.replace(next);
            return View.of(r);
        });
    }

    @PostMapping("/api/burst")
    BurstTest.Outcome burst(@RequestBody BurstRequest q) {
        return burst.run(whole(q.events(), "The number of events", 1, BurstTest.MAX_EVENTS));
    }

    @PostMapping("/api/reset")
    View reset(@RequestHeader(name = ROOM, required = false) String room) {
        return rooms.with(room, r -> {
            r.replace(Samples.day());
            return View.of(r);
        });
    }

    private View change(String room, String day, Consumer<Day> work) {
        return rooms.change(room, day, r -> {
            work.accept(r.day());
            return View.of(r);
        });
    }

    private static int channel(Day d, Integer i) {
        if (i == null || i < 0 || i >= d.channels.size()) throw new Refused("Choose a channel from the list.");
        return i;
    }

    private static int whole(Integer v, String name, int min, int max) {
        if (v == null || v < min || v > max) throw new Refused("%s has to be a whole number from %,d to %,d.".formatted(name, min, max));
        return v;
    }
}
