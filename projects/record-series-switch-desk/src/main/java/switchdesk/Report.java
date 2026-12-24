package switchdesk;

/** The page a records officer keeps with the move. */
final class Report {
    private Report() {}

    static String of(Desk desk, String code) {
        var s = desk.series(code);
        var c = desk.check(code);
        boolean byNew = desk.answering(code).equals("NEW");
        var out = new StringBuilder();
        out.append("SIGN-OFF REPORT (invented sample data)\n\n");
        out.append(s.name()).append(", ").append(s.from()).append(" to ").append(s.to()).append('\n');
        out.append("Answering now: ").append(byNew ? "new system" : "old system").append('\n');
        out.append(byNew ? "Can it go back? " : "May it move? ").append(View.verdict(c, byNew, desk.waiting(code), desk.oldSystemTakesEdits())).append("\n\nRECORDS\n");
        out.append("%d in the old system = %d the same + %d accepted with damage + %d edited since the copy + %d different + %d missing\n"
            .formatted(c.oldCount(), c.same(), c.accepted(), c.editedSince(), c.different(), c.missing()));
        c.causes().forEach((cause, list) -> out.append("- ").append(cause.heading).append(": ").append(list.size()).append(" (")
            .append(String.join(", ", list.stream().limit(20).map(Difference::id).toList())).append(list.size() > 20 ? ", ..." : "").append(")\n"));
        out.append("\nLOADING RULES\n").append(Desk.describe(desk.rules(code))).append('\n');
        var unmapped = desk.unmappedCodes(code);
        if (!unmapped.isEmpty()) out.append("No rule, loads as open: ").append(String.join(", ", unmapped)).append('\n');
        out.append("\nDECISIONS ON DAMAGED FILES\n");
        var decisions = desk.decisions(code);
        if (decisions.isEmpty()) out.append("None\n");
        decisions.forEach(d -> out.append("- ").append(d.id()).append(": ")
            .append(d.decision() == Decision.USE_SPARE ? "spare copy loaded" : "moved with damage and a public note").append(". ").append(d.reason()).append('\n'));
        out.append("\nWHAT HAPPENED (newest first, UTC)\n");
        desk.events(code).forEach(e -> out.append("- ").append(e.at()).append("  ").append(e.text()).append('\n'));
        return out.toString();
    }
}
