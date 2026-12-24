package switchdesk;

import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.TreeSet;

/** What the screen shows for one series. */
record View(List<Tab> series, Selected selected) {
    record Tab(String code, String name, int from, int to, boolean ready, String answering, String status) {}

    record Group(Cause cause, String heading, String harm, int total, List<Difference> records, List<Advisor.Option> options) {}

    record Choice(String value, String label) {}

    record Selected(String code, String name, String answering, boolean ready, boolean clear, String verdict, String detail, Check check, List<Group> groups,
                    Rules rules, List<Choice> codes, NewStore.Copy copy, List<Desk.Waiting> waiting, boolean oldSystemTakesEdits,
                    List<NewStore.Decided> decisions, List<NewStore.Event> events, List<Choice> oldAccess, List<Choice> newAccess) {}

    static View of(Desk desk, String code) {
        var chosen = desk.series(code);
        var tabs = new ArrayList<Tab>();
        Check check = null;
        for (var s : desk.series()) {
            var c = desk.check(s.code());
            boolean byNew = desk.answering(s.code()).equals("NEW");
            if (s == chosen) check = c;
            tabs.add(new Tab(s.code(), s.name(), s.from(), s.to(), c.ready(), desk.answering(s.code()),
                byNew ? "Moved" : c.ready() ? "May move" : Words.count(c.different() + c.missing() + c.extra(), "record") + " in the way"));
        }
        boolean byNew = desk.answering(code).equals("NEW");
        var waiting = desk.waiting(code);
        var options = check.ready() ? Map.<Cause, List<Advisor.Option>>of() : desk.advice(code);
        var groups = new ArrayList<Group>();
        for (var e : check.causes().entrySet()) {
            groups.add(new Group(e.getKey(), e.getKey().heading, e.getKey().harm, e.getValue().size(), e.getValue(),
                options.getOrDefault(e.getKey(), List.of()).stream().limit(4).toList()));
        }
        var inUse = new TreeSet<String>();
        desk.oldRows(code).forEach(r -> inUse.add(r.code()));
        return new View(tabs, new Selected(code, chosen.name(), desk.answering(code), check.ready(),
            byNew ? waiting.isEmpty() && desk.oldSystemTakesEdits() : check.ready(), verdict(check, byNew, waiting, desk.oldSystemTakesEdits()),
            detail(check, byNew, waiting), check, groups, desk.rules(code), choices(OldSystem.CODES).stream().filter(c -> inUse.contains(c.value())).toList(),
            desk.copyState(code), waiting, desk.oldSystemTakesEdits(), desk.decisions(code), desk.events(code),
            choices(OldSystem.CODES), choices(NewSystem.ACCESS)));
    }

    private static List<Choice> choices(Map<String, String> from) {
        return from.entrySet().stream().map(e -> new Choice(e.getKey(), e.getValue())).toList();
    }

    static String verdict(Check check, boolean byNew, List<Desk.Waiting> waiting, boolean oldTakesEdits) {
        if (byNew && !waiting.isEmpty()) return "No. Going back now would lose an edit.";
        if (byNew) return oldTakesEdits ? "Yes. Going back would lose no edit." : "No. " + Desk.NO_EDITS;
        if (check.ready() && check.accepted() > 0) return "Yes. Every record gives the same answer or has a decision with a reason.";
        return check.ready() ? "Yes. Every record gives the same answer in both systems." : "No. " + Words.worst(check);
    }

    static String detail(Check check, boolean byNew, List<Desk.Waiting> waiting) {
        if (byNew) return waiting.isEmpty() ? "Every edit made in the new system is also in the old one." : Words.count(waiting.size(), "record") + " in the old system " + (waiting.size() == 1 ? "is" : "are") + " behind.";
        if (check.ready()) {
            var notes = new ArrayList<String>();
            if (check.editedSince() > 0) notes.add(Words.count(check.editedSince(), "staff edit") + " since the copy will be carried over during the switch.");
            if (check.accepted() > 0) notes.add(Words.count(check.accepted(), "damaged file") + (check.accepted() == 1 ? " moves" : " move") + " with a public note.");
            return notes.isEmpty() ? "The switch compares them once more before it takes effect." : String.join(" ", notes);
        }
        return check.newCount() == check.oldCount() ? "The record count matches, so a count check would have let this through." : "The new system holds " + check.newCount() + " of " + check.oldCount() + " records.";
    }
}
