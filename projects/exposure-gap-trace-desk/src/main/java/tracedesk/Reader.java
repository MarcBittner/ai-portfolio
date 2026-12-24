package tracedesk;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.StringReader;
import java.time.DateTimeException;
import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.OffsetDateTime;
import java.time.ZoneOffset;
import java.time.format.DateTimeFormatter;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.regex.Pattern;
import javax.xml.stream.XMLInputFactory;
import javax.xml.stream.XMLStreamConstants;
import javax.xml.stream.XMLStreamException;
import javax.xml.stream.XMLStreamReader;

/** Reads the five files: personnel XML, hygiene JSON, HL7 v2 lab results, and two small CSV tables. */
final class Reader {
    static final List<String> FILES = List.of("personnel.xml", "samples.json", "results.hl7", "sites.csv", "crosswalk.csv");
    private static final int MAX_ITEMS = 3000, MAX_SEGMENTS = 600;
    private static final Pattern PERSON = Pattern.compile("\\d{10}");
    private static final DateTimeFormatter HL7_TIME = DateTimeFormatter.ofPattern("yyyyMMddHHmmss");
    private static final ObjectMapper JSON = new ObjectMapper();

    private Reader() {}

    static Sources read(Map<String, String> files) {
        for (String name : FILES) if (files.get(name) == null) throw new Invalid(name, null, "This file is missing.");
        Map<String, Sources.Site> sites = sites(files.get("sites.csv"));
        Map<String, String> crosswalk = crosswalk(files.get("crosswalk.csv"), sites);
        Map<String, Sources.Person> people = new LinkedHashMap<>();
        List<Sources.Segment> segments = personnel(files.get("personnel.xml"), people, sites);
        List<Sources.Message> messages = new ArrayList<>(samples(files.get("samples.json")));
        messages.addAll(results(files.get("results.hl7")));
        Set<String> seen = new HashSet<>(), samples = new HashSet<>(), results = new HashSet<>();
        int items = 0;
        for (Sources.Message m : messages) {
            String file = m.items().stream().anyMatch(Sources.Item::isResult) ? "results.hl7" : "samples.json";
            if (!seen.add(m.id())) throw new Invalid(file, null, "Message " + clip(m.id()) + " is in the files twice. Each message needs its own ID.");
            for (Sources.Item i : m.items()) {
                if (!i.isResult()) samples.add(i.id());
                else if (samples.contains(i.id()) || !results.add(i.id())) throw new Invalid(file, null, "The ID " + clip(i.id()) + " is already used for another sample or result.");
            }
            items += m.items().size();
        }
        if (items > MAX_ITEMS) throw new Invalid("samples.json", null, "At most " + MAX_ITEMS + " samples and results can be traced at once.");
        return new Sources(people, segments, sites, crosswalk, messages);
    }

    private static List<Sources.Segment> personnel(String text, Map<String, Sources.Person> people, Map<String, Sources.Site> sites) {
        String file = "personnel.xml";
        List<Sources.Segment> out = new ArrayList<>();
        XMLInputFactory factory = XMLInputFactory.newFactory();
        factory.setProperty(XMLInputFactory.SUPPORT_DTD, false);
        factory.setProperty(XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES, false);
        try {
            XMLStreamReader xml = factory.createXMLStreamReader(new StringReader(text));
            while (xml.hasNext()) {
                int event = xml.next();
                if (event == XMLStreamConstants.DTD) throw new Invalid(file, xml.getLocation().getLineNumber(), "A DOCTYPE is not accepted.");
                if (event != XMLStreamConstants.START_ELEMENT || !xml.getLocalName().equals("segment")) continue;
                int line = xml.getLocation().getLineNumber();
                String person = person(file, line, attribute(xml, "person", line));
                LocalDate born = date(file, line, attribute(xml, "born", line));
                LocalDate from = date(file, line, attribute(xml, "from", line)), to = date(file, line, attribute(xml, "to", line));
                String site = attribute(xml, "site", line);
                if (!sites.containsKey(site)) throw new Invalid(file, line, "Site " + clip(site) + " is not in sites.csv.");
                if (to.isBefore(from)) throw new Invalid(file, line, "The stay ends before it starts.");
                Sources.Person known = people.computeIfAbsent(person, id -> new Sources.Person(id, born, label(people.size())));
                if (!known.born().equals(born)) throw new Invalid(file, line, "The same person has two birth dates.");
                out.add(new Sources.Segment(attribute(xml, "id", line), known, site, from, to));
                if (out.size() > MAX_SEGMENTS) throw new Invalid(file, line, "At most " + MAX_SEGMENTS + " stays can be read.");
            }
        } catch (XMLStreamException e) {
            throw new Invalid(file, e.getLocation() == null ? null : e.getLocation().getLineNumber(), "This is not well-formed XML.");
        }
        if (out.isEmpty()) throw new Invalid(file, null, "There is no segment element, so there is nobody to trace.");
        return out;
    }

    private static String attribute(XMLStreamReader xml, String name, int line) {
        String value = xml.getAttributeValue(null, name);
        if (value == null || value.isBlank()) throw new Invalid("personnel.xml", line, "The segment has no " + name + ".");
        return value.strip();
    }

    private static List<Sources.Message> samples(String text) {
        String file = "samples.json";
        JsonNode root;
        try {
            root = JSON.readTree(text);
        } catch (JsonProcessingException e) {
            throw new Invalid(file, e.getLocation() == null ? null : e.getLocation().getLineNr(), "This is not valid JSON.");
        }
        if (root == null || !root.isArray()) throw new Invalid(file, 1, "The file must be a list of batches.");
        List<Sources.Message> out = new ArrayList<>();
        for (JsonNode batch : root) {
            String id = word(file, batch, "batch", "a batch");
            if (!batch.path("samples").isArray()) throw new Invalid(file, null, "Batch " + clip(id) + " has no list of samples.");
            if (!batch.path("count").canConvertToInt()) throw new Invalid(file, null, "Batch " + clip(id) + " has no count.");
            List<Sources.Item> items = new ArrayList<>();
            Set<String> seen = new HashSet<>();
            for (JsonNode s : batch.get("samples")) {
                String name = word(file, s, "id", "a sample in " + clip(id)), where = "sample " + clip(name);
                if (!s.path("version").canConvertToInt()) throw new Invalid(file, null, where + ": version must be a whole number.");
                if (!seen.add(name)) throw new Invalid(file, null, where + " is in batch " + clip(id) + " twice.");
                Instant taken;
                try {
                    taken = OffsetDateTime.parse(word(file, s, "taken", where)).toInstant();
                } catch (DateTimeException e) {
                    throw new Invalid(file, null, where + ": taken must be a time like 2019-03-11T21:40:00Z.");
                }
                items.add(new Sources.Item(name, s.get("version").asInt(), word(file, s, "site", where), null, null, sane(file, where, taken),
                        word(file, s, "agent", where), number(file, s, "value", where), word(file, s, "unit", where), number(file, s, "limit", where),
                        number(file, s, "lat", where), number(file, s, "lon", where)));
            }
            out.add(new Sources.Message(id, batch.get("count").asInt(), items));
        }
        return out;
    }

    private static List<Sources.Message> results(String text) {
        String file = "results.hl7";
        List<Sources.Message> out = new ArrayList<>();
        String[] lines = text.split("\r\n|\r|\n", -1);
        String control = null, person = null;
        List<Sources.Item> items = new ArrayList<>();
        LocalDate born = null;
        Instant taken = null;
        for (int i = 0; i < lines.length; i++) {
            int line = i + 1;
            if (lines[i].isBlank()) continue;
            String[] f = lines[i].strip().split("\\|", -1);
            switch (f[0]) {
                case "MSH" -> {
                    if (f.length < 12 || f[9].isBlank()) throw new Invalid(file, line, "MSH-10, the message control ID, is missing.");
                    if (control != null) out.add(labMessage(control, items));
                    items = new ArrayList<>();
                    control = f[9];
                    person = null;
                    taken = null;
                }
                case "PID" -> {
                    if (f.length < 8) throw new Invalid(file, line, "PID needs an ID in PID-3 and a birth date in PID-7.");
                    person = person(file, line, f[3].split("\\^", -1)[0]);
                    born = date(file, line, f[7].length() == 8 ? f[7].substring(0, 4) + "-" + f[7].substring(4, 6) + "-" + f[7].substring(6) : f[7]);
                }
                case "OBR" -> taken = f.length > 7 ? hl7Time(file, line, f[7]) : null;
                case "OBX" -> {
                    if (control == null || person == null || taken == null) throw new Invalid(file, line, "OBX must follow MSH, PID and an OBR with a time in OBR-7.");
                    String[] code = f.length > 3 ? f[3].split("\\^", -1) : new String[0];
                    if (code.length < 2 || f.length < 8) throw new Invalid(file, line, "OBX needs a coded test in OBX-3, a value, a unit and a range in OBX-7.");
                    double value = number(file, line, f[5], "OBX-5"), limit = number(file, line, f[7].substring(f[7].lastIndexOf('-') + 1), "The top of the range in OBX-7");
                    // A panel has several OBX lines. The first result carries the message's ID, the others a number behind it.
                    String id = items.isEmpty() ? control : control + "-" + (items.size() + 1);
                    items.add(new Sources.Item(id, 1, null, person, born, taken, clip(code[1]), value, clip(f[6]), limit, 0, 0));
                }
                default -> {
                    // Other segments of a message have no part in the trace. Text that is no message must not vanish in silence.
                    if (control == null && !f[0].equals("FHS") && !f[0].equals("BHS")) throw new Invalid(file, line, "An HL7 v2 message must start with an MSH segment.");
                }
            }
        }
        if (control != null) out.add(labMessage(control, items));
        return out;
    }

    private static Sources.Message labMessage(String control, List<Sources.Item> items) {
        if (items.isEmpty()) throw new Invalid("results.hl7", null, "Message " + clip(control) + " has no OBX segment, so it holds no result.");
        return new Sources.Message(control, items.size(), items);
    }

    private static Instant hl7Time(String file, int line, String text) {
        try {
            LocalDateTime local = LocalDateTime.parse(text.substring(0, 14), HL7_TIME);
            return sane(file, "OBR-7", local.toInstant(text.length() > 14 ? ZoneOffset.of(text.substring(14)) : ZoneOffset.UTC));
        } catch (DateTimeException | IndexOutOfBoundsException e) {
            throw new Invalid(file, line, "OBR-7 must be a time like 20190415083000+0000.");
        }
    }

    private static Map<String, Sources.Site> sites(String text) {
        String file = "sites.csv";
        Map<String, Sources.Site> out = new LinkedHashMap<>();
        for (Line l : table(file, text, "site,name,utc_offset,lat,lon")) {
            try {
                Sources.Site site = new Sources.Site(l.cell[0], l.cell[1], ZoneOffset.of(l.cell[2]), number(file, l.number, l.cell[3], "lat"), number(file, l.number, l.cell[4], "lon"));
                if (out.put(site.code(), site) != null) throw new Invalid(file, l.number, "This site is in the table twice.");
            } catch (DateTimeException e) {
                throw new Invalid(file, l.number, "utc_offset must look like +04:30.");
            }
        }
        if (out.isEmpty() || out.size() > 40) throw new Invalid(file, null, "The table needs 1 to 40 sites.");
        return out;
    }

    private static Map<String, String> crosswalk(String text, Map<String, Sources.Site> sites) {
        Map<String, String> out = new LinkedHashMap<>();
        for (Line l : table("crosswalk.csv", text, "feed_code,site")) {
            if (!sites.containsKey(l.cell[1])) throw new Invalid("crosswalk.csv", l.number, "Site " + clip(l.cell[1]) + " is not in sites.csv.");
            if (out.put(l.cell[0], l.cell[1]) != null) throw new Invalid("crosswalk.csv", l.number, "This feed code is in the table twice.");
        }
        return out;
    }

    private record Line(int number, String[] cell) {}

    private static List<Line> table(String file, String text, String head) {
        String[] lines = text.replace("\ufeff", "").split("\r\n|\r|\n", -1);
        if (!lines[0].strip().equalsIgnoreCase(head)) throw new Invalid(file, 1, "The first line must be: " + head);
        int columns = head.split(",").length;
        List<Line> out = new ArrayList<>();
        for (int i = 1; i < lines.length; i++) {
            if (lines[i].isBlank()) continue;
            String[] cell = lines[i].split(",", -1);
            if (cell.length != columns) throw new Invalid(file, i + 1, "This line needs " + columns + " cells.");
            for (int c = 0; c < columns; c++) if ((cell[c] = cell[c].strip()).isEmpty() || cell[c].length() > 60) throw new Invalid(file, i + 1, "A cell is empty or longer than 60 characters.");
            out.add(new Line(i + 1, cell));
        }
        return out;
    }

    private static String word(String file, JsonNode node, String name, String where) {
        JsonNode v = node.path(name);
        if (!v.isTextual() || v.asText().isBlank() || v.asText().length() > 80) throw new Invalid(file, null, where + ": " + name + " must be a text of 1 to 80 characters.");
        return v.asText().strip();
    }

    private static double number(String file, JsonNode node, String name, String where) {
        if (!node.path(name).isNumber() || !Double.isFinite(node.get(name).asDouble())) throw new Invalid(file, null, where + ": " + name + " must be a number.");
        return node.get(name).asDouble();
    }

    private static double number(String file, int line, String text, String what) {
        try {
            double value = Double.parseDouble(text.strip());
            if (Double.isFinite(value)) return value;
        } catch (NumberFormatException e) { /* said below */ }
        throw new Invalid(file, line, what + " must be a number.");
    }

    /** The message never repeats the ID, because messages end up in logs. */
    private static String person(String file, int line, String id) {
        if (!PERSON.matcher(id).matches()) throw new Invalid(file, line, "The person ID must have 10 digits. This one has " + id.length() + " characters.");
        return id;
    }

    private static LocalDate date(String file, int line, String text) {
        try {
            LocalDate day = LocalDate.parse(text);
            if (day.getYear() >= 1900 && day.getYear() <= 2100) return day;
        } catch (DateTimeException e) { /* said below */ }
        throw new Invalid(file, line, "A date must look like 2019-03-12 and lie between 1900 and 2100.");
    }

    private static Instant sane(String file, String where, Instant t) {
        int year = t.atOffset(ZoneOffset.UTC).getYear();
        if (year < 1950 || year > 2100) throw new Invalid(file, null, where + ": the time must lie between 1950 and 2100.");
        return t;
    }

    static String label(int n) {
        return "Person " + (n < 26 ? String.valueOf((char) ('A' + n)) : String.valueOf(n + 1));
    }

    private static String clip(String s) {
        return s.length() > 40 ? s.substring(0, 40) : s;
    }
}
