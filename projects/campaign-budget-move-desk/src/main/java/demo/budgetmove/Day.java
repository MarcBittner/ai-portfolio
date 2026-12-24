package demo.budgetmove;

import java.util.ArrayList;
import java.util.List;
import java.util.Locale;

/**
 * One campaign day: a budget, its channels, and at most one move of money between two of them.
 * The rule: the worst cases of all channels together never exceed the budget. A raise is sent only
 * for money that a lowered channel can surely no longer bill.
 * Not safe for two threads; Rooms holds a lock for each day.
 */
final class Day {
    static final int END = 24 * 60;
    static final int NOON = 12 * 60;
    static final int ASK_AGAIN_AFTER = 5;
    private static final int MAX_LOG = 60;
    private static final int MAX_PASTED = 10_000;

    enum Step { UNKNOWN, WAITING_FOR_REPORT, RAISE_UNKNOWN, DONE }

    record Line(int minute, String text, String tone) {}

    /** The same day run by a desk that sends both changes at once and trusts them. */
    record Shortcut(List<Long> bills, long total) {}

    static final class Move {
        final int from;
        final int to;
        final long amount;
        final long lowerTo;
        final long raiseTo;
        final AdSystem.Fault fault;
        final Shortcut shortcut;
        final long raiseFrom;
        boolean done;

        Move(int from, int to, long amount, long lowerTo, long raiseFrom, long raiseTo, AdSystem.Fault fault, Shortcut shortcut) {
            this.from = from;
            this.to = to;
            this.amount = amount;
            this.lowerTo = lowerTo;
            this.raiseFrom = raiseFrom;
            this.raiseTo = raiseTo;
            this.fault = fault;
            this.shortcut = shortcut;
        }
    }

    final long budget;
    final List<Channel> channels = new ArrayList<>();
    final List<AdSystem> systems = new ArrayList<>();
    final List<Line> log = new ArrayList<>();
    private int now;
    private Move move;
    private int pastedLines;

    Day(long budget, List<ChannelSetup> setups) {
        this.budget = budget;
        long worst = 0;
        for (int i = 0; i < setups.size(); i++) {
            ChannelSetup s = setups.get(i);
            worst += s.worstCase(s.cap());
            channels.add(new Channel(s));
            systems.add(new AdSystem(s, i + 1));
        }
        if (worst > budget) {
            throw new Refused("With these caps the channels can bill %s, which is more than the budget of %s. Lower a cap or raise the budget."
                    .formatted(Money.show(worst), Money.show(budget)));
        }
        while (now < NOON) tick();
        log.clear();
    }

    int now() {
        return now;
    }

    Move move() {
        return move;
    }

    /** Where the move stands, read from the two channels, or null when there is none. */
    Step step() {
        if (move == null) return null;
        if (move.done) return Step.DONE;
        if (channels.get(move.from).open() != null) return Step.UNKNOWN;
        if (channels.get(move.to).open() != null) return Step.RAISE_UNKNOWN;
        return Step.WAITING_FOR_REPORT;
    }

    long raised() {
        return channels.get(move.to).confirmedCap() - move.raiseFrom;
    }

    long worstCase() {
        long sum = 0;
        for (Channel c : channels) sum += c.worstCase();
        return sum;
    }

    long free() {
        return Math.max(budget - worstCase(), 0);
    }

    /** What this channel may bill at most, given the worst case of the others. */
    private long room(Channel c) {
        return budget - (worstCase() - c.worstCase());
    }

    /** The largest cap for this channel within that money. A channel that already spent more is not raised. */
    private static long capWithin(Channel c, long money) {
        return c.spent() > money ? c.confirmedCap() : Math.max(c.confirmedCap(), c.setup.capWithin(money));
    }

    long billed() {
        long sum = 0;
        for (AdSystem s : systems) sum += s.billed();
        return sum;
    }

    // Moving money

    record Plan(long lowerTo, long raiseTo, long raiseNow, long raiseLater, int knownAt) {}

    /** What a move would do from here, if every answer comes back. Sends nothing. */
    Plan plan(int from, int to, long amount) {
        if (from == to) throw new Refused("Choose two different channels.");
        if (now >= END) throw new Refused("The day is over. Reset the sample data to plan another move.");
        if (moving()) throw new Refused(409, "A move is still running. Let it finish first.");
        for (Channel c : channels) {
            if (c.waitsForReport() >= 0) throw new Refused(409, "A lowered channel is still waiting for its report. Let that finish first.");
        }
        Channel a = channels.get(from);
        Channel b = channels.get(to);
        long lowerTo = a.confirmedCap() - amount;
        if (a.setup.worstCase(Math.max(lowerTo, 0)) < a.spent() || lowerTo < 0) {
            throw new Refused("%s has already spent %s of its %s cap. It can give up %s at most."
                    .formatted(a.setup.name(), Money.show(a.spent()), Money.show(a.confirmedCap()), Money.show(canGiveUp(a))));
        }
        long raiseTo = b.confirmedCap() + amount;
        long later = Math.min(raiseTo, capWithin(b, room(b) + a.worstCase() - a.setup.worstCase(lowerTo)));
        long soon = Math.min(later, capWithin(b, room(b)));
        return new Plan(lowerTo, raiseTo, soon - b.confirmedCap(), later - soon, now + a.setup.reportLag());
    }

    private static long canGiveUp(Channel a) {
        long lowest = a.spent() <= 0 ? 0 : a.setup.capWithin(a.spent() - 1) + 1;
        return Math.max(a.confirmedCap() - lowest, 0);
    }

    void start(int from, int to, long amount, AdSystem.Fault fault) {
        Plan p = plan(from, to, amount);
        systems.get(from).failNext(fault);
        Shortcut shortcut = shortcut(from, p.lowerTo(), to, p.raiseTo());
        move = new Move(from, to, amount, p.lowerTo(), channels.get(to).confirmedCap(), p.raiseTo(), fault, shortcut);
        say("Move %s from %s to %s.".formatted(Money.show(amount), name(from), name(to)), "");
        ask(from, p.lowerTo());
        raise();
    }

    /** Sends the open request once more. The new version makes any earlier copy still under way worthless. */
    void askAgain() {
        int which = !moving() ? -1 : openChannel(0);
        if (which < 0) throw new Refused(409, "Nothing is unanswered, so there is nothing to ask again.");
        ask(which, channels.get(which).open().cap());
        raise();
    }

    private boolean moving() {
        return move != null && !move.done;
    }

    /** The channel of this move that has left a request unanswered for this many minutes, or -1. */
    private int openChannel(int minutes) {
        for (int i : new int[] {move.from, move.to}) {
            AdSystem.Request r = channels.get(i).open();
            if (r != null && now - channels.get(i).askedAt() >= minutes) return i;
        }
        return -1;
    }

    private void ask(int which, long cap) {
        Channel c = channels.get(which);
        AdSystem.Request r = c.request(cap, now);
        if (systems.get(which).setCap(r, now)) {
            c.confirmed(now);
            say("%s confirmed a cap of %s (request %d).".formatted(name(which), Money.show(cap), r.version()), "good");
        } else {
            say("%s did not answer request %d. Its cap may have changed or not, so both caps count.".formatted(name(which), r.version()), "warn");
        }
    }

    /** Raises the receiving channel as far as the free money allows, and closes the move when it is settled. */
    private void raise() {
        if (!moving()) return;
        Channel a = channels.get(move.from);
        Channel b = channels.get(move.to);
        if (b.open() != null) return;
        long cap = Math.min(move.raiseTo, capWithin(b, room(b)));
        if (cap > b.confirmedCap()) ask(move.to, cap);
        if (b.open() != null || a.open() != null || a.waitsForReport() >= 0) return;
        move.done = true;
        long less = move.amount - raised();
        say(less == 0 ? "The move is complete."
                : "The move is complete. %s of it was not handed on, because it may already be spent or has to cover an overrun.".formatted(Money.show(less)), "good");
    }

    private Shortcut shortcut(int from, long lowerTo, int to, long raiseTo) {
        List<AdSystem> twin = systems.stream().map(AdSystem::copy).toList();
        twin.get(from).setCap(new AdSystem.Request(1_000_000, lowerTo), now);
        twin.get(to).setCap(new AdSystem.Request(1_000_000, raiseTo), now);
        for (int m = now; m < END; m++) for (AdSystem s : twin) s.serve(m);
        List<Long> bills = twin.stream().map(AdSystem::billed).toList();
        return new Shortcut(bills, bills.stream().mapToLong(Long::longValue).sum());
    }

    // Time

    void pass(int minutes) {
        for (int i = 0; i < minutes && now < END; i++) tick();
        if (now == END) settle();
    }

    /** Lets time pass until the move is done, or needs nothing more than the end of the day. */
    void untilMoved() {
        if (!moving()) throw new Refused(409, "No move is running.");
        while (now < END && moving()) tick();
        if (now == END) settle();
    }

    void untilEnd() {
        pass(END);
    }

    private void tick() {
        for (AdSystem s : systems) s.serve(now);
        now++;
        for (int i = 0; i < channels.size(); i++) readReport(i, now - systems.get(i).setup.reportLag());
        if (!moving()) return;
        if (openChannel(ASK_AGAIN_AFTER) >= 0) askAgain();
        else raise();
    }

    private void readReport(int i, int through) {
        Channel c = channels.get(i);
        if (through <= c.reportedThrough()) return;
        for (AdSystem.Spend s : systems.get(i).report(c.reportedThrough(), through)) {
            if (c.ledger.add(s.id(), s.amount()) == SpendLedger.Result.CONFLICT) {
                c.dispute(s.amount());
                say("%s reports event %d with another amount than the one booked. Both count until a person settles it.".formatted(name(i), s.id()), "warn");
            }
        }
        boolean waited = c.waitsForReport() >= 0;
        c.reportsCover(through);
        if (waited && c.waitsForReport() < 0) {
            say("The reports of %s now reach %s, past the change. The old cap no longer counts.".formatted(name(i), clock(through)), "good");
        }
    }

    /** After midnight the last reports come in, and the ledger can be held against the bills. */
    private void settle() {
        for (int i = 0; i < channels.size(); i++) readReport(i, END);
        long bill = billed();
        say("The day is over. The channels billed %s of %s.".formatted(Money.show(bill), Money.show(budget)), bill <= budget ? "good" : "bad");
    }

    // Reports a person brings

    record Pasted(int added, int duplicates, int refused, List<String> problems) {}

    Pasted paste(int channel, String text) {
        String[] lines = text.strip().split("\\R");
        if (text.isBlank()) throw new Refused("Paste at least one line: event id, time, amount.");
        if (lines.length > 2000) throw new Refused("Paste at most 2,000 lines at a time.");
        if (pastedLines + lines.length > MAX_PASTED) throw new Refused("A day takes at most 10,000 lines. Reset the sample data to start a new day.");
        pastedLines += lines.length;
        Channel c = channels.get(channel);
        int added = 0;
        int duplicates = 0;
        int refused = 0;
        List<String> problems = new ArrayList<>();
        for (int i = 0; i < lines.length; i++) {
            if (lines[i].isBlank()) continue;
            try {
                String[] p = lines[i].split("[;,\\t]", 3);
                if (p.length != 3) throw new Refused("needs three parts: event id, time, amount");
                String id = p[0].strip();
                if (!id.matches("\\d{1,18}")) throw new Refused("the event id has to be a number of up to 18 digits");
                int minute = minute(p[1].strip());
                if (minute >= now) throw new Refused(p[1].strip() + " is still to come, it is " + clock(now));
                long amount = Money.parse(p[2], "the amount", true);
                switch (c.ledger.add(Long.parseLong(id), amount)) {
                    case NEW -> {
                        added++;
                        if (amount < 0) c.credit(-amount);
                    }
                    case DUPLICATE -> duplicates++;
                    case CONFLICT -> throw new Refused("event " + id + " is already booked with another amount. Send a correction under its own id");
                }
            } catch (Refused e) {
                refused++;
                String why = e.getMessage();
                if (problems.size() < 20) problems.add("Line " + (i + 1) + ": " + why + (why.endsWith(".") ? "" : "."));
            }
        }
        say("Report for %s: %d new, %d already booked, %d refused.".formatted(name(channel), added, duplicates, refused), refused == 0 ? "" : "warn");
        raise();
        return new Pasted(added, duplicates, refused, problems);
    }

    private static int minute(String text) {
        if (!text.matches("([01]?\\d|2[0-3]):[0-5]\\d")) throw new Refused("the time has to look like 11:42");
        String[] p = text.split(":");
        return Integer.parseInt(p[0]) * 60 + Integer.parseInt(p[1]);
    }

    static String clock(int minute) {
        return String.format(Locale.US, "%02d:%02d", minute / 60, minute % 60);
    }

    String name(int i) {
        return channels.get(i).setup.name();
    }

    private void say(String text, String tone) {
        log.add(new Line(now, text, tone));
        if (log.size() > MAX_LOG) log.removeFirst();
    }
}
