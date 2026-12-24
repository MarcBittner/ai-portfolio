package tracedesk;

import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;
import java.util.List;
import java.util.Map;

/** What the source systems sent, read straight from their own files. */
record Sources(Map<String, Person> people, List<Segment> segments, Map<String, Site> sites, Map<String, String> crosswalk, List<Message> messages) {

    record Person(String id, LocalDate born, String label) {}

    record Segment(String id, Person person, String site, LocalDate from, LocalDate to) {
        boolean covers(LocalDate day) {
            return !day.isBefore(from) && !day.isAfter(to);
        }
    }

    record Site(String code, String name, ZoneOffset offset, double lat, double lon) {}

    /** An area sample has a site and no person. A lab result has a person and no site. */
    record Item(String id, int version, String site, String person, LocalDate born, Instant taken, String what, double value, String unit, double limit,
                double lat, double lon) {
        boolean isResult() {
            return person != null;
        }
    }

    /** `count` is what the sender says is inside. */
    record Message(String id, int count, List<Item> items) {}
}
