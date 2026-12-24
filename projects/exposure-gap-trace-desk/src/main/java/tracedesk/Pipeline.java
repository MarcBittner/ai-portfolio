package tracedesk;

import java.time.LocalDate;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.function.Predicate;

/** The interface itself: gateway, translation, matching and load, each with the rule it is given. */
final class Pipeline {
    /** The gateway passes on this many characters of a batch and closes the list, so what arrives is valid JSON. */
    static final int GATEWAY_LIMIT = 2400;

    /** One sample or result in the record, with the people it is linked to. */
    record Entry(int version, String message, Set<String> people) {}

    /** The exposure record: one entry for each sample or result ID. */
    static final class Store {
        /** Keeps one reader's file from filling the memory every other visitor shares. */
        static final int MAX_LINKS = 20_000;
        final Map<String, Entry> entries = new HashMap<>();
        private int links;

        static Invalid tooMany() {
            return new Invalid("personnel.xml", null, "Under at least one of the rules these files make more than " + MAX_LINKS + " links between people and samples. Use fewer people or samples.");
        }

        /** Returns whether the record changed. */
        boolean put(String item, Entry entry) {
            Entry before = entries.put(item, entry);
            links += entry.people().size() - (before == null ? 0 : before.people().size());
            if (links > MAX_LINKS) throw tooMany();
            return !entry.equals(before);
        }
    }

    private final Sources sources;
    private final Map<String, List<Sources.Segment>> stays = new HashMap<>();
    /** What the gateway lets through of each message. It is asked for each entry and each choice, so it is worked out once. */
    private final Map<String, List<Sources.Item>> cut = new HashMap<>();

    Pipeline(Sources sources) {
        this.sources = sources;
        for (Sources.Segment s : sources.segments()) stays.computeIfAbsent(s.site(), k -> new ArrayList<>()).add(s);
    }

    List<Sources.Item> arrive(Sources.Message m, Rules rules) {
        if (rules.count() == Rules.Count.REFUSE) return m.count() == m.items().size() ? m.items() : List.of();
        return cut.computeIfAbsent(m.id(), k -> cut(m));
    }

    private static List<Sources.Item> cut(Sources.Message m) {
        int size = 60;
        List<Sources.Item> out = new ArrayList<>();
        for (Sources.Item item : m.items()) {
            if (!item.isResult() && (size += length(item)) > GATEWAY_LIMIT) break;
            out.add(item);
        }
        return out;
    }

    /** How many messages the sender needs so that each one passes the gateway whole. */
    static int parts(Sources.Message m) {
        int parts = 1, size = 60;
        for (Sources.Item item : m.items()) {
            if (!item.isResult() && size + length(item) > GATEWAY_LIMIT) {
                parts++;
                size = 60;
            }
            size += length(item);
        }
        return parts;
    }

    /** The length of a sample as compact JSON, with the comma behind it. */
    static int length(Sources.Item i) {
        return ("{\"id\":\"" + i.id() + "\",\"version\":" + i.version() + ",\"site\":\"" + i.site() + "\",\"taken\":\"" + i.taken() + "\",\"agent\":\"" + i.what()
                + "\",\"value\":" + i.value() + ",\"unit\":\"" + i.unit() + "\",\"limit\":" + i.limit() + ",\"lat\":" + i.lat() + ",\"lon\":" + i.lon() + "},").length();
    }

    String site(Sources.Item item, Rules rules) {
        String chosen = rules.sites().get(item.site());
        return chosen != null ? chosen : sources.crosswalk().get(item.site());
    }

    LocalDate day(Sources.Item item, Rules.Day rule, Sources.Site site) {
        return item.taken().atOffset(rule == Rules.Day.LOCAL ? site.offset() : ZoneOffset.UTC).toLocalDate();
    }

    static String asSent(String person, Rules.Id rule) {
        return rule == Rules.Id.NUMBER ? String.valueOf(Long.parseLong(person)) : person;
    }

    Set<String> match(Sources.Item item, Rules rules) {
        Set<String> out = new LinkedHashSet<>();
        if (item.isResult()) {
            if (rules.id() == Rules.Id.BIRTH) {
                sources.people().values().stream().filter(p -> p.born().equals(item.born()) && p.id().endsWith(item.person().substring(6)))
                        .findFirst().ifPresent(p -> out.add(p.id()));
            } else {
                String id = asSent(item.person(), rules.id());
                if (sources.people().containsKey(id)) out.add(id);
            }
            return out;
        }
        Sources.Site site = sources.sites().get(site(item, rules));
        if (site == null) return out;
        LocalDate day = day(item, rules.day(), site);
        int slack = rules.day() == Rules.Day.WIDE ? 1 : 0;
        for (Sources.Segment s : stays.getOrDefault(site.code(), List.of())) {
            if (!day.isBefore(s.from().minusDays(slack)) && !day.isAfter(s.to().plusDays(slack))) out.add(s.person().id());
        }
        return out;
    }

    /** Loads one message and returns how many entries it changed. An entry is replaced as a whole, so loading again changes nothing. */
    int load(Store store, Sources.Message m, Rules rules) {
        return load(store, m, rules, i -> true);
    }

    private int load(Store store, Sources.Message m, Rules rules, Predicate<Sources.Item> wanted) {
        int changed = 0;
        for (Sources.Item item : arrive(m, rules)) {
            if (!wanted.test(item)) continue;
            Entry held = store.entries.get(item.id());
            if (rules.order() == Rules.Order.VERSION && held != null && held.version() > item.version()) continue;
            if (store.put(item.id(), new Entry(item.version(), m.id(), match(item, rules)))) changed++;
        }
        return changed;
    }

    Store run(Rules rules) {
        return run(rules, i -> true);
    }

    /** Runs all messages, but loads only the wanted samples and results. */
    Store run(Rules rules, Predicate<Sources.Item> wanted) {
        Store store = new Store();
        for (Sources.Message m : sources.messages()) load(store, m, rules, wanted);
        return store;
    }
}
