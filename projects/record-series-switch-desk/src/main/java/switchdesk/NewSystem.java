package switchdesk;

import java.util.Map;

/** How the new system reads its own rows. */
final class NewSystem {
    static final Map<String, String> ACCESS = new java.util.TreeMap<>(Map.of(
        "OPEN", "Open", "PART", "Partly closed", "CLOSED", "Closed", "YEARS_75", "Closed for 75 years"));

    private NewSystem() {}

    static Answer answer(NewRow row, int thisYear) {
        return answer(row, thisYear, Hash.sha256(row.file()));
    }

    static Answer answer(NewRow row, int thisYear, String sha256) {
        var access = row.access().equals("YEARS_75")
            ? (thisYear > Dates.parse(row.date()).year() + 75 ? Access.OPEN : Access.CLOSED)
            : Access.valueOf(row.access());
        return new Answer(row.id(), row.title(), row.date(), access, sha256);
    }
}
