package demo.budgetmove;

import java.util.ArrayList;
import java.util.List;

/** What the page shows. Amounts are in grosze. Bills appear only when the day is over: a desk cannot see them earlier. */
record View(String dayId, String clock, boolean over, long budget, long worstCase, long free,
            List<ChannelView> channels, MoveView move, End end, List<LineView> log) {

    record CapView(long cap, long worstCase, String since, String until, boolean confirmed) {}

    record ChannelView(String name, long cap, long reported, long worstCase, String reportedThrough, int reportLag,
                       int overrunPercent, boolean unanswered, String waitsFor, List<CapView> caps) {}

    record MoveView(String step, int from, int to, long amount, long lowerTo, long raiseTo, long raised, String fault) {}

    record Bill(long billed, long ledger, long shortcut) {}

    record End(long billed, List<Bill> bills, Long shortcutTotal) {}

    record LineView(String clock, String text, String tone) {}

    static View of(Rooms.Room room) {
        Day d = room.day();
        List<ChannelView> channels = new ArrayList<>();
        for (Channel c : d.channels) {
            int waits = c.waitsForReport();
            channels.add(new ChannelView(c.setup.name(), c.confirmedCap(), c.ledger.total(), c.worstCase(),
                    Day.clock(Math.max(c.reportedThrough(), 0)), c.setup.reportLag(), c.setup.overrunPercent(),
                    c.open() != null, waits < 0 ? null : Day.clock(waits),
                    c.ceilings().stream().map(x -> new CapView(x.cap(), c.setup.worstCase(x.cap()), Day.clock(x.since()),
                            x.inForce() ? null : Day.clock(x.until()), x.confirmed())).toList()));
        }
        Day.Move m = d.move();
        MoveView move = m == null ? null : new MoveView(d.step().name(), m.from, m.to, m.amount, m.lowerTo, m.raiseTo, d.raised(), m.fault.name());
        boolean over = d.now() == Day.END;
        End end = null;
        if (over) {
            List<Bill> bills = new ArrayList<>();
            for (int i = 0; i < d.channels.size(); i++) {
                bills.add(new Bill(d.systems.get(i).billed(), d.channels.get(i).ledger.total(), m == null ? 0 : m.shortcut.bills().get(i)));
            }
            end = new End(d.billed(), bills, m == null ? null : m.shortcut.total());
        }
        return new View(room.dayId(), Day.clock(d.now()), over, d.budget, d.worstCase(), d.free(), channels, move, end,
                d.log.stream().map(l -> new LineView(Day.clock(l.minute()), l.text(), l.tone())).toList().reversed());
    }
}
