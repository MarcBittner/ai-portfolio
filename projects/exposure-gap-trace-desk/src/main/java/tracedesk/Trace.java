package tracedesk;

import java.time.LocalDate;
import java.time.ZoneOffset;
import java.time.format.DateTimeFormatter;
import java.util.ArrayList;
import java.util.Collection;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.TreeSet;
import java.util.stream.Collectors;

/** Compares the record with what was sent, and says at which stop each gap began. */
final class Trace {
    static final List<String> STOPS = List.of("gateway", "translate", "match", "load");
    private static final Map<String, String> STOP_OF = Map.of("count", "gateway", "id", "translate", "site", "translate", "day", "match", "order", "load");
    private static final DateTimeFormatter TIME = DateTimeFormatter.ofPattern("yyyy-MM-dd HH:mm");

    enum State { OK, MISSING, OLD, WRONG }

    /** One sample or result against one person. `cause` is the fault that made it wrong, or null. */
    record Link(String person, String item, State state, String cause) {}

    record Totals(int expected, int missing, int old, int wrong, int people) {}

    record Stop(String key, int in, int lost) {}

    record Option(String value, int gaps, int wrong) {}

    record Fault(String key, String code, String stop, String chosen, int gaps, int wrong, List<Option> options, List<String> evidence) {}

    record Stay(String site, String from, String to) {}

    record Row(String id, String day, String site, String what, String value, String limit, boolean over, State now, State after, String held) {}

    record PersonRows(String label, String masked, List<Stay> stays, List<Row> rows) {}

    record Hop(String stop, String text, boolean ok) {}

    record Pending(String message, int items, int changes, int parts) {}

    record Report(Totals before, Totals now, Totals after, List<Stop> stops, List<Fault> faults, List<PersonRows> people, List<Pending> replay, List<String> done,
                  List<Hop> hops, List<String> warnings, String note) {}

    private final Sources s;
    private final Pipeline pipe;
    private final Map<String, Truth.Expected> truth;
    private final Map<String, Sources.Message> messages = new LinkedHashMap<>();
    private final Map<String, Set<String>> passed = new HashMap<>();
    private final Map<String, Optional<Sources.Site>> places = new HashMap<>();

    Trace(Sources s) {
        this.s = s;
        this.pipe = new Pipeline(s);
        this.truth = Truth.of(s);
        if (truth.values().stream().mapToInt(e -> e.people().size()).sum() > Pipeline.Store.MAX_LINKS) throw Pipeline.Store.tooMany();
        for (Sources.Message m : s.messages()) messages.put(m.id(), m);
    }

    /** The record as it is: loaded by today's code, then with the finished messages replayed under the new rules. */
    Pipeline.Store record(Rules rules, List<String> done) {
        Pipeline.Store store = pipe.run(Rules.TODAY);
        for (String id : done) pipe.load(store, message(id), rules);
        return store;
    }

    private Sources.Message message(String id) {
        Sources.Message m = messages.get(id);
        if (m == null) throw new Invalid("done", null, "There is no message with that ID.");
        return m;
    }

    List<Link> compare(Pipeline.Store store, Rules rules, Set<String> underRules) {
        return compare(store, rules, underRules, truth.values());
    }

    private List<Link> compare(Pipeline.Store store, Rules rules, Set<String> underRules, Collection<Truth.Expected> wanted) {
        List<Link> out = new ArrayList<>();
        for (Truth.Expected e : wanted) {
            Pipeline.Entry held = store.entries.get(e.item().id());
            Set<String> have = held == null ? Set.of() : held.people();
            boolean old = held != null && held.version() < e.item().version();
            Rules used = underRules.contains(e.message()) ? rules : Rules.TODAY;
            for (String person : e.people()) {
                if (have.contains(person) && !old) out.add(new Link(person, e.item().id(), State.OK, null));
                else out.add(new Link(person, e.item().id(), have.contains(person) ? State.OLD : State.MISSING, cause(e, person, used)));
            }
            for (String person : have) {
                if (!e.people().contains(person)) out.add(new Link(person, e.item().id(), State.WRONG, old ? "order" : wrongBy(e.item(), underRules.contains(held.message()) ? rules : Rules.TODAY)));
            }
        }
        return out;
    }

    /** Follows the payload and stops at the first place where this person's link is lost. */
    private String cause(Truth.Expected e, String person, Rules rules) {
        if (!arrived(e, rules)) return "count";
        if (pipe.match(e.item(), rules).contains(person)) return "order";
        return wrongBy(e.item(), rules);
    }

    private boolean arrived(Truth.Expected e, Rules rules) {
        Sources.Message m = messages.get(e.message());
        return passed.computeIfAbsent(rules.count() + " " + m.id(), k -> pipe.arrive(m, rules).stream().map(Sources.Item::id).collect(Collectors.toSet())).contains(e.item().id());
    }

    /** The site where a sample was really taken. */
    private Sources.Site place(Sources.Item item) {
        return places.computeIfAbsent(item.id() + " " + item.version(), k -> Optional.ofNullable(Truth.site(s, item))).orElse(null);
    }

    private String wrongBy(Sources.Item item, Rules rules) {
        if (item.isResult()) return "id";
        Sources.Site right = place(item);
        return right != null && right.code().equals(pipe.site(item, rules)) ? "day" : "site";
    }

    private List<Link> under(Rules rules) {
        return compare(pipe.run(rules), rules, messages.keySet());
    }

    static Totals totals(List<Link> links) {
        int ok = 0, missing = 0, old = 0, wrong = 0;
        Set<String> people = new HashSet<>();
        for (Link l : links) {
            switch (l.state()) {
                case OK -> ok++;
                case MISSING -> missing++;
                case OLD -> old++;
                case WRONG -> wrong++;
            }
            if (l.state() != State.OK) people.add(l.person());
        }
        return new Totals(ok + missing + old, missing, old, wrong, people.size());
    }

    /** Messages that would still change the record under these rules, in the order they were sent. */
    List<Pending> pending(Rules rules, List<String> done) {
        Pipeline.Store store = record(rules, done);
        Map<String, Pipeline.Entry> start = Map.copyOf(store.entries);
        List<Pending> out = new ArrayList<>();
        for (Sources.Message m : s.messages()) {
            int changes = pipe.load(store, m, rules);
            if (changes > 0 && !done.contains(m.id())) out.add(new Pending(m.id(), m.items().size(), changes, Pipeline.parts(m)));
        }
        // Two messages can overwrite each other and end where they began. Then there is nothing to repair.
        return start.equals(store.entries) ? List.of() : out;
    }

    record Replayed(List<String> done, int messages, int changed, int skipped, boolean stopped) {}

    static class Refused extends RuntimeException {
        Refused(String message) {
            super(message);
        }
    }

    /**
     * Replays message by message. `stop` breaks off after half of them, as a lost connection would. `again` sends the finished
     * ones once more. A repair that writes into a wrong person's record is refused as a whole.
     */
    Replayed replay(Rules rules, List<String> done, boolean stop, boolean again) {
        checkSites(rules);
        int wrong = totals(under(rules)).wrong();
        if (wrong > 0) throw new Refused("Replay refused: these rules would put " + wrong + (wrong == 1 ? " entry" : " entries") + " into the wrong person's record.");
        Pipeline.Store store = record(rules, done);
        List<String> todo = again ? done : pending(rules, done).stream().map(Pending::message).toList();
        int run = stop ? Math.ceilDiv(todo.size(), 2) : todo.size(), changed = 0;
        Set<String> after = new LinkedHashSet<>(done);
        for (String id : todo.subList(0, run)) {
            changed += pipe.load(store, message(id), rules);
            after.add(id);
        }
        return new Replayed(List.copyOf(after), run, changed, again ? 0 : done.size(), run < todo.size());
    }

    private void checkSites(Rules rules) {
        for (Map.Entry<String, String> e : rules.sites().entrySet()) {
            if (!s.sites().containsKey(e.getValue())) throw new Invalid("rules", null, "A feed code is mapped to a site that is not in sites.csv.");
        }
    }

    Report report(Rules rules, List<String> done, String pickPerson, String pickItem) {
        checkSites(rules);
        done.forEach(this::message);
        List<Link> before = compare(pipe.run(Rules.TODAY), Rules.TODAY, Set.of());
        Pipeline.Store store = record(rules, done);
        List<Link> now = compare(store, rules, Set.copyOf(done)), after = under(rules);
        List<Pending> pending = pending(rules, done);
        List<Fault> faults = faults(rules, before, after);
        return new Report(totals(before), totals(now), totals(after), stops(now), faults, people(store, now, after), pending, done,
                pickPerson == null || pickItem == null ? null : hops(pickPerson, pickItem, rules, done, store), warnings(rules), note(rules, faults, totals(before), totals(now), totals(after), pending, done));
    }

    private static List<Stop> stops(List<Link> links) {
        int in = (int) links.stream().filter(l -> l.state() != State.WRONG).count();
        List<Stop> out = new ArrayList<>();
        for (String stop : STOPS) {
            int lost = (int) links.stream().filter(l -> l.state() != State.WRONG && l.cause() != null && STOP_OF.get(l.cause()).equals(stop)).count();
            out.add(new Stop(stop, in, lost));
            in -= lost;
        }
        return out;
    }

    private static int count(List<Link> links, String cause, boolean wrong) {
        return (int) links.stream().filter(l -> cause.equals(l.cause()) && (l.state() == State.WRONG) == wrong).count();
    }

    private Fault fault(String key, List<Link> before, List<Link> after, String chosen, Map<String, Rules> choices) {
        List<Option> options = new ArrayList<>();
        choices.forEach((name, r) -> {
            List<Link> links = under(r);
            options.add(new Option(name, count(links, key, false), count(links, key, true)));
        });
        return new Fault(key, null, STOP_OF.get(key), chosen, count(after, key, false), count(after, key, true), options, evidence(key, null, before, after));
    }

    private List<Fault> faults(Rules r, List<Link> before, List<Link> after) {
        List<Fault> out = new ArrayList<>();
        Map<String, Rules> choices = new LinkedHashMap<>();
        for (Rules.Count v : Rules.Count.values()) choices.put(v.name(), new Rules(v, r.id(), r.day(), r.order(), r.sites()));
        out.add(fault("count", before, after, r.count().name(), choices));
        choices = new LinkedHashMap<>();
        for (Rules.Id v : Rules.Id.values()) choices.put(v.name(), new Rules(r.count(), v, r.day(), r.order(), r.sites()));
        out.add(fault("id", before, after, r.id().name(), choices));
        for (String code : openCodes()) {
            // Another mapping of this code can change only the samples that carry it.
            Map<String, Truth.Expected> carry = truth.values().stream().filter(e -> code.equals(e.item().site())).collect(Collectors.toMap(e -> e.item().id(), e -> e));
            List<Option> options = new ArrayList<>();
            List<String> values = new ArrayList<>(List.of(""));
            values.addAll(s.sites().keySet());
            for (String value : values) {
                Map<String, String> sites = new HashMap<>(r.sites());
                if (value.isEmpty()) sites.remove(code);
                else sites.put(code, value);
                Rules one = new Rules(r.count(), r.id(), r.day(), r.order(), sites);
                List<Link> links = compare(pipe.run(one, i -> carry.containsKey(i.id())), one, messages.keySet(), carry.values());
                options.add(new Option(value, count(links, "site", false), count(links, "site", true)));
            }
            List<Link> mine = ofCode(after, code);
            out.add(new Fault("site", code, "translate", r.sites().getOrDefault(code, ""), count(mine, "site", false), count(mine, "site", true), options, evidence("site", code, before, after)));
        }
        choices = new LinkedHashMap<>();
        for (Rules.Day v : Rules.Day.values()) choices.put(v.name(), new Rules(r.count(), r.id(), v, r.order(), r.sites()));
        out.add(fault("day", before, after, r.day().name(), choices));
        choices = new LinkedHashMap<>();
        for (Rules.Order v : Rules.Order.values()) choices.put(v.name(), new Rules(r.count(), r.id(), r.day(), v, r.sites()));
        out.add(fault("order", before, after, r.order().name(), choices));
        return out;
    }

    private List<Link> ofCode(List<Link> links, String code) {
        return links.stream().filter(l -> code.equals(truth.get(l.item()).item().site())).toList();
    }

    /** Feed codes that no table line explains, or whose table line names a place far from where the samples were taken. */
    private Set<String> openCodes() {
        Set<String> out = new TreeSet<>();
        for (Truth.Expected e : truth.values()) {
            if (e.item().isResult()) continue;
            Sources.Site right = place(e.item());
            String told = s.crosswalk().get(e.item().site());
            if (told == null || right != null && !right.code().equals(told)) out.add(e.item().site());
        }
        if (out.size() > 8) throw new Invalid("crosswalk.csv", null, out.size() + " feed codes have no fitting line in the table. At most 8 can be traced at once.");
        return out;
    }

    private String label(String person) {
        return s.people().get(person).label();
    }

    private List<String> evidence(String key, String code, List<Link> before, List<Link> after) {
        List<Link> hit = new ArrayList<>();
        Set<String> seen = new HashSet<>();
        for (List<Link> links : List.of(after, before)) {
            for (Link l : links) if (key.equals(l.cause()) && (code == null || code.equals(truth.get(l.item()).item().site())) && seen.add(l.item() + l.person())) hit.add(l);
        }
        hit.sort(Comparator.comparing(Link::item).thenComparing(l -> label(l.person())));
        Set<String> out = new LinkedHashSet<>();
        if (key.equals("count")) {
            for (Sources.Message m : s.messages()) {
                int passed = pipe.arrive(m, Rules.TODAY).size();
                if (m.count() != m.items().size()) out.add(m.id() + " says " + m.count() + " inside, but the sender put in " + m.items().size() + ". The sender has to correct it.");
                else if (passed < m.count()) out.add(m.id() + " says " + m.count() + " inside. " + passed + " came through and the answer was 200 OK. It fits in " + Pipeline.parts(m) + " smaller messages.");
            }
        } else for (Link l : hit) {
            Truth.Expected e = truth.get(l.item());
            Sources.Item i = e.item();
            String who = label(l.person());
            switch (key) {
                case "id" -> {
                    if (l.state() == State.WRONG) out.add(i.id() + " landed on " + who + ", who shares the last four digits and the birth date.");
                    else if (i.person().startsWith("0")) out.add(i.id() + " for " + who + ": the ID " + mask(i.person()) + " left the translator as " + mask(Pipeline.asSent(i.person(), Rules.Id.NUMBER)) + ".");
                }
                case "site" -> {
                    Sources.Site right = place(i);
                    if (right == null) {
                        out.add(i.id() + " was taken more than 10 km from every site, so nothing confirms this mapping.");
                        break;
                    }
                    double km = Truth.km(right.lat(), right.lon(), i.lat(), i.lon());
                    out.add(i.id() + " was taken " + (km < 1 ? "less than 1 km" : Math.round(km) + " km") + " from " + right.name() + ".");
                }
                case "day" -> out.add(dayText(i, l));
                default -> out.add(i.id() + " version " + i.version() + " reads " + number(i.value()) + " " + i.unit() + older(i) + ".");
            }
        }
        return out.stream().limit(6).toList();
    }

    private String older(Sources.Item i) {
        return s.messages().stream().flatMap(m -> m.items().stream()).filter(x -> x.id().equals(i.id()) && x.version() < i.version()).reduce((a, b) -> b)
                .map(x -> ". Version " + x.version() + " with " + number(x.value()) + " came after it and replaced it").orElse("");
    }

    private String dayText(Sources.Item i, Link l) {
        Sources.Site site = place(i);
        LocalDate local = i.taken().atOffset(site.offset()).toLocalDate();
        String times = i.id() + ": " + TIME.format(i.taken().atOffset(ZoneOffset.UTC)) + " UTC is " + TIME.format(i.taken().atOffset(site.offset())) + " at " + site.name() + ". ";
        for (Sources.Segment g : s.segments()) {
            if (!g.person().id().equals(l.person()) || !g.site().equals(site.code())) continue;
            if (l.state() != State.WRONG && g.covers(local)) return times + label(l.person()) + (g.from().equals(local) ? " arrived that day." : " was there that day.");
            if (l.state() == State.WRONG && g.to().isBefore(local) && !g.to().isBefore(local.minusDays(2))) return times + label(l.person()) + " had left on " + g.to() + ".";
            if (l.state() == State.WRONG && g.from().isAfter(local) && !g.from().isAfter(local.plusDays(2))) return times + label(l.person()) + " arrived only on " + g.from() + ".";
        }
        return times;
    }

    private List<PersonRows> people(Pipeline.Store store, List<Link> now, List<Link> after) {
        Map<String, State> later = new HashMap<>();
        for (Link l : after) later.put(l.person() + l.item(), l.state());
        Map<String, Map<String, State>> byPerson = new HashMap<>();
        for (Link l : now) byPerson.computeIfAbsent(l.person(), k -> new HashMap<>()).put(l.item(), l.state());
        // A repair can add an entry that the record of today does not hold at all.
        for (Link l : after) if (l.state() == State.WRONG) byPerson.computeIfAbsent(l.person(), k -> new HashMap<>()).putIfAbsent(l.item(), null);
        List<PersonRows> out = new ArrayList<>();
        for (Sources.Person p : s.people().values()) {
            List<Row> rows = new ArrayList<>();
            byPerson.getOrDefault(p.id(), Map.of()).forEach((id, state) -> {
                Sources.Item i = truth.get(id).item();
                Sources.Site site = i.isResult() ? null : place(i);
                Pipeline.Entry held = store.entries.get(id);
                rows.add(new Row(id, i.taken().atOffset(site == null ? ZoneOffset.UTC : site.offset()).toLocalDate().toString(), site == null ? null : site.code(), i.what(),
                        number(i.value()) + " " + i.unit(), number(i.limit()) + " " + i.unit(), i.value() > i.limit(), state, later.get(p.id() + id),
                        state == State.OLD ? number(version(id, held).value()) + " " + i.unit() : null));
            });
            rows.sort(Comparator.comparing(Row::day).thenComparing(Row::id));
            out.add(new PersonRows(p.label(), mask(p.id()), s.segments().stream().filter(g -> g.person().equals(p))
                    .map(g -> new Stay(g.site(), g.from().toString(), g.to().toString())).toList(), rows));
        }
        return out;
    }

    private Sources.Item version(String id, Pipeline.Entry held) {
        return messages.get(held.message()).items().stream().filter(i -> i.id().equals(id)).findFirst().orElseThrow();
    }

    /** What each stop did with one sample or result for one person, under the rules that message was last loaded with. */
    private List<Hop> hops(String personLabel, String id, Rules rules, List<String> done, Pipeline.Store store) {
        Truth.Expected e = truth.get(id);
        Sources.Person p = s.people().values().stream().filter(x -> x.label().equals(personLabel)).findFirst().orElse(null);
        if (e == null || p == null) return null;
        Sources.Item i = e.item();
        Sources.Message m = messages.get(e.message());
        Rules r = done.contains(e.message()) ? rules : Rules.TODAY;
        List<Hop> out = new ArrayList<>();
        out.add(new Hop("sent", m.id() + " holds " + id + (i.isResult() ? " for " + mask(i.person()) : " from " + i.site() + ", taken " + TIME.format(i.taken().atOffset(ZoneOffset.UTC)) + " UTC")
                + ", version " + i.version() + ", value " + number(i.value()) + " " + i.unit() + ".", true));
        List<Sources.Item> arrived = pipe.arrive(m, r);
        boolean here = arrived.stream().anyMatch(x -> x.id().equals(id));
        String through = r.count() == Rules.Count.REFUSE && Pipeline.parts(m) > 1 ? "Sent again in " + Pipeline.parts(m) + " smaller messages. All " + m.count() + " came through."
                : arrived.size() + " of " + m.count() + " came through. " + (here ? "This one is among them." : "This one was cut off. The sender got 200 OK.");
        out.add(new Hop("gateway", through, here));
        Pipeline.Entry held = store.entries.get(id);
        boolean linked = held != null && held.people().contains(p.id()), wanted = e.people().contains(p.id());
        if (here) {
            Sources.Site right = place(i), site = i.isResult() ? null : s.sites().get(pipe.site(i, r));
            if (i.isResult()) {
                String as = r.id() == Rules.Id.BIRTH ? "last four digits and birth date" : mask(Pipeline.asSent(i.person(), r.id()));
                boolean kept = r.id() == Rules.Id.BIRTH ? pipe.match(i, r).equals(e.people()) : Pipeline.asSent(i.person(), r.id()).equals(i.person());
                out.add(new Hop("translate", "The ID went on as " + as + (kept ? "." : r.id() == Rules.Id.NUMBER ? ". It became a number and lost its leading zero." : ", which more than one person has."), kept));
            } else {
                out.add(new Hop("translate", site == null ? "Feed code " + i.site() + " is not in the crosswalk. The sample went on without a site." : i.site() + " became " + site.name() + ".",
                        site != null && site.equals(right)));
            }
            Set<String> found = pipe.match(i, r);
            boolean hit = found.contains(p.id());
            String how = i.isResult() ? "The ID was looked up in the personnel list. " : site == null ? "No site, so no stay could be compared. "
                    : "Compared as " + pipe.day(i, r.day(), site) + (r.day() == Rules.Day.LOCAL ? ", the day at the site" : r.day() == Rules.Day.WIDE ? " in UTC, a day more either way" : ", the day in UTC") + ". ";
            out.add(new Hop("match", how + (hit ? p.label() + " was found." : p.label() + " was not found.") + (hit != wanted ? (wanted ? " The stay does cover the sample." : " The entry belongs to someone else.") : ""), hit == wanted));
        }
        boolean old = held != null && held.version() < i.version();
        out.add(new Hop("load", !linked ? "Not in the record of " + p.label() + "." : old ? "The record holds version " + held.version() + " with " + number(version(id, held).value()) + " " + i.unit() + ", loaded after version " + i.version() + "."
                : "In the record of " + p.label() + ", version " + held.version() + ".", linked == wanted && !old));
        return out;
    }

    private List<String> warnings(Rules rules) {
        List<String> out = new ArrayList<>();
        long unknown = truth.values().stream().filter(e -> e.item().isResult() && !s.people().containsKey(e.item().person())).count();
        long placeless = truth.values().stream().filter(e -> !e.item().isResult() && place(e.item()) == null).count();
        if (unknown > 0) out.add("Lab results with a person ID that is not in the personnel file: " + unknown + ". They are not counted as gaps.");
        if (placeless > 0) out.add("Samples with an unknown feed code, more than 10 km from every site: " + placeless + ". They are not counted as gaps.");
        return out;
    }

    private String note(Rules r, List<Fault> faults, Totals before, Totals now, Totals after, List<Pending> pending, List<String> done) {
        StringBuilder b = new StringBuilder("INTERFACE CORRECTION NOTE (from a simulated interface)\n\nRule changes\n");
        int changes = 0;
        for (Fault f : faults) {
            String text = switch (f.key() + ":" + f.chosen()) {
                case "count:REFUSE" -> "Gateway: compare the count with what arrived. Refuse a short message and ask for smaller parts.";
                case "id:TEXT" -> "Translator: keep the person ID as text of 10 characters.";
                case "id:BIRTH" -> "Translator: match on the last four digits and the birth date.";
                case "day:LOCAL" -> "Matching: use the day at the site, from the site's UTC offset.";
                case "day:WIDE" -> "Matching: accept one day more on both sides of a stay.";
                case "order:VERSION" -> "Load: a lower version never replaces a higher one.";
                default -> f.key().equals("site") && !f.chosen().isEmpty() ? "Crosswalk: " + f.code() + " is " + f.chosen() + "." : null;
            };
            if (text != null) b.append(++changes).append(". ").append(text).append('\n');
        }
        if (changes == 0) b.append("None yet.\n");
        b.append("\nRecord             before    now  after\n");
        line(b, "Missing entries", before.missing(), now.missing(), after.missing());
        line(b, "Old versions", before.old(), now.old(), after.old());
        line(b, "In a wrong record", before.wrong(), now.wrong(), after.wrong());
        line(b, "People affected", before.people(), now.people(), after.people());
        b.append("After: when all messages are replayed.\n\nReplayed: ").append(done.isEmpty() ? "nothing yet" : String.join(", ", done));
        b.append("\nStill to replay: ").append(pending.isEmpty() ? "nothing" : String.join(", ", pending.stream().map(Pending::message).toList()));
        return b.append("\nPersonal data: this note holds message IDs and counts, no person IDs.\n").toString();
    }

    private static void line(StringBuilder b, String name, int x, int y, int z) {
        b.append(String.format("%-18s %6d %6d %6d%n", name, x, y, z));
    }

    /** Keeps the first digit, because a lost leading zero is the thing to see, and the last two. */
    static String mask(String id) {
        return id.length() < 4 ? "*".repeat(id.length()) : id.charAt(0) + "*".repeat(id.length() - 3) + id.substring(id.length() - 2);
    }

    static String number(double v) {
        return v == Math.rint(v) && Math.abs(v) < 1e9 ? String.valueOf((long) v) : String.valueOf(v);
    }
}
