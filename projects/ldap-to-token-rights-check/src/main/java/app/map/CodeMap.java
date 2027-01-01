package app.map;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

public record CodeMap(List<String> tables, List<Part> parts, List<Entry> entries, List<Access> access,
        List<Check> checks, List<NotRead> notRead, Map<String, List<Mark>> marks) {

    public record Part(String id, String name, boolean listed, List<String> files) {
    }

    public record Entry(String handler, String kind, String method, String path, String action, boolean amounts,
            String part, String file, int line) {
    }

    public record Access(String entry, String table, boolean write, String file, int line) {
    }

    public record Check(String entry, String call, String file, int line) {
    }

    public record NotRead(String file, int line, String why) {
    }

    public record Mark(String file, int line, String why) {
    }

    public record Reach(Set<String> files, List<Mark> marks) {
    }

    public record Piece(String name, List<String> files, List<String> after, String risk, String why, String check,
            List<Mark> marks) {
    }

    public static final List<String> UPGRADES = List.of("ldap", "driver");

    private static final Set<String> MONEY = Set.of("payments", "ledger_entries");

    public Part part(String id) {
        return parts.stream().filter(p -> p.id().equals(id)).findFirst().orElse(null);
    }

    public Reach reach(String upgrade) {
        List<Mark> found = marks.getOrDefault(upgrade, List.of());
        Set<String> files = new LinkedHashSet<>();
        found.forEach(m -> files.add(m.file()));
        return new Reach(files, found);
    }

    /** The change cut into pieces: what everything else depends on comes first. */
    public List<Piece> pieces(String upgrade) {
        Reach reach = reach(upgrade);
        boolean ldap = upgrade.equals("ldap");
        List<Piece> pieces = new ArrayList<>();
        Set<String> done = new LinkedHashSet<>();
        String first;
        if (ldap) {
            List<Mark> mapping = reach.marks().stream()
                    .filter(m -> m.file().endsWith("limits.xml") || m.file().endsWith(".ldif")).toList();
            pieces.add(piece("Group mapping", mapping, List.of(), "High", "It decides how much each person can pay.",
                    "Run before and after: no person gains or loses any action at any limit."));
            List<Mark> signIn = reach.marks().stream()
                    .filter(m -> m.why().equals("talks to the directory") || m.why().equals("follows groups inside groups")
                            || m.file().endsWith(".properties"))
                    .toList();
            pieces.add(piece("Sign-in class", signIn, List.of("Group mapping"), "High",
                    "Every request and job passes through it.",
                    "Run before and after on all " + entries.size() + " requests and jobs, plus expired and foreign tokens."));
            first = "Sign-in class";
            signIn.forEach(m -> done.add(m.file()));
            mapping.forEach(m -> done.add(m.file()));
        } else {
            List<Mark> setup = reach.marks().stream()
                    .filter(m -> m.file().endsWith(".properties") || m.file().endsWith("Database.java")).toList();
            pieces.add(piece("Connection setup", setup, List.of(), "High", "Every part opens its connection here.",
                    "The program starts and opens a connection with the new driver."));
            first = "Connection setup";
            setup.forEach(m -> done.add(m.file()));
        }
        for (Part part : parts) {
            List<Mark> own = reach.marks().stream()
                    .filter(m -> part.files().contains(m.file()) && !done.contains(m.file())).toList();
            if (own.isEmpty()) {
                continue;
            }
            List<Entry> served = entries.stream().filter(e -> e.part().equals(part.id())).toList();
            Set<String> written = new LinkedHashSet<>();
            for (Access a : access) {
                if (a.write() && served.stream().anyMatch(e -> e.handler().equals(a.entry()))) {
                    written.add(a.table());
                }
            }
            boolean money = written.stream().anyMatch(MONEY::contains);
            String risk;
            String why;
            if (!part.listed()) {
                risk = "High";
                why = "It was missing from the list the team was given" + (money ? " and it books money." : ".");
            } else if (money) {
                risk = "High";
                why = "It changes money records.";
            } else if (!written.isEmpty()) {
                risk = "Medium";
                why = "It changes stored records, not money.";
            } else {
                risk = "Low";
                why = "It changes no records by itself.";
            }
            String check;
            List<String> actions = served.stream().map(Entry::action).toList();
            if (ldap) {
                check = actions.isEmpty() ? "Run before and after." : "Same answers before and after for: " + String.join(", ", actions) + ".";
            } else {
                long statements = own.stream().filter(m -> m.why().equals("runs SQL through the driver")).count();
                long byHand = notRead.stream().filter(n -> part.files().contains(n.file()) && n.why().startsWith("SQL")).count();
                check = statements == 0 ? "It still compiles and starts."
                        : "Run its " + statements + " SQL statement" + (statements == 1 ? "" : "s") + " on the new driver"
                                + (byHand > 0 ? "; " + byHand + " must be tried by hand (table name set at run time)." : ".");
            }
            pieces.add(piece(part.name(), own, List.of(first), risk, why, check));
        }
        return pieces;
    }

    private static Piece piece(String name, List<Mark> marks, List<String> after, String risk, String why, String check) {
        Map<String, Mark> files = new LinkedHashMap<>();
        marks.forEach(m -> files.putIfAbsent(m.file(), m));
        return new Piece(name, List.copyOf(files.keySet()), after, risk, why, check, marks);
    }
}
