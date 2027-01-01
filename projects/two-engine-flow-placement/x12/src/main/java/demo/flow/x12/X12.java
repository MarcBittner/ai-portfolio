package demo.flow.x12;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * X12 envelopes with * between elements, ~ after segments. The codes used are the published ones:
 * TA1 note codes (element I18), AK5 (718) and AK9 (716).
 */
public final class X12 {

    private static final String SEPARATOR = "*";
    private static final String TERMINATOR = "~";

    private X12() {
    }

    public static Received read(String raw) {
        List<Segment> segments = split(raw.strip());
        if (segments.isEmpty() || !segments.get(0).id().equals("ISA")) {
            throw new X12Fault("022", "000000000", "The file does not begin with an ISA envelope.");
        }
        Segment isa = segments.get(0);
        String control = isa.elements().size() >= 13 ? isa.get(13) : "000000000";
        Segment last = segments.get(segments.size() - 1);
        if (isa.elements().size() < 16 || !last.id().equals("IEA")
                || !raw.strip().endsWith(TERMINATOR)) {
            throw new X12Fault("023", control, "The file ends before its closing IEA segment: it was cut off.");
        }
        if (!last.get(2).equals(control)) {
            throw new X12Fault("001", control, "The control number at the end differs from the one at the start.");
        }
        if (segments.size() < 4 || !segments.get(1).id().equals("GS")
                || !segments.get(segments.size() - 2).id().equals("GE") || !last.get(1).equals("1")) {
            throw new X12Fault("022", control, "The envelope does not hold exactly one functional group.");
        }
        Segment gs = segments.get(1);
        Segment ge = segments.get(segments.size() - 2);

        List<Transaction> sets = new ArrayList<>();
        Map<String, String> errors = new LinkedHashMap<>();
        List<String> details = new ArrayList<>();
        int index = 2;
        while (index < segments.size() - 2) {
            Segment st = segments.get(index);
            if (!st.id().equals("ST")) {
                throw new X12Fault("024", control, "Expected ST and found " + st.id() + ".");
            }
            int end = index + 1;
            while (end < segments.size() - 2 && !segments.get(end).id().equals("SE")) {
                end++;
            }
            Segment se = segments.get(end);
            if (!se.id().equals("SE")) {
                throw new X12Fault("024", control, "A transaction set has no SE segment.");
            }
            String number = st.get(2);
            int arrived = end - index + 1;
            if (!se.get(1).equals(Integer.toString(arrived))) {
                errors.put(number, "4");
                details.add("SE says " + se.get(1) + " segments; " + arrived + " arrived.");
            } else if (!se.get(2).equals(number)) {
                errors.put(number, "3");
                details.add("The set's control number differs between ST and SE.");
            }
            sets.add(new Transaction(st.get(1), number, List.copyOf(segments.subList(index + 1, end))));
            index = end + 1;
        }
        String groupError = "";
        if (!ge.get(1).equals(Integer.toString(sets.size()))) {
            groupError = "5";
            details.add("GE says " + ge.get(1) + " sets; " + sets.size() + " arrived.");
        } else if (!ge.get(2).equals(gs.get(6))) {
            groupError = "4";
            details.add("The group's control number differs between GS and GE.");
        }
        Interchange interchange = new Interchange(isa.get(6).strip(), isa.get(8).strip(), isa.get(9),
                isa.get(10), control, gs.get(1), gs.get(6), List.copyOf(sets));
        int declared = groupError.equals("5") && ge.get(1).matches("\\d{1,6}") ? Integer.parseInt(ge.get(1)) : sets.size();
        return new Received(interchange, errors, groupError, declared, String.join(" ", details));
    }

    private static List<Segment> split(String raw) {
        List<Segment> segments = new ArrayList<>();
        for (String part : raw.split(TERMINATOR)) {
            String text = part.strip();
            if (text.isEmpty()) {
                continue;
            }
            String[] fields = text.split("\\*", -1);
            segments.add(new Segment(fields[0], List.of(fields).subList(1, fields.length)));
        }
        return segments;
    }

    public static String write(Interchange interchange) {
        StringBuilder out = new StringBuilder();
        append(out, Segment.of("ISA", "00", " ".repeat(10), "00", " ".repeat(10), "ZZ", pad(interchange.sender()),
                "ZZ", pad(interchange.receiver()), interchange.date(), interchange.time(), "U", "00401",
                interchange.control(), "0", "T", ">"));
        append(out, Segment.of("GS", interchange.functionalCode(), interchange.sender(), interchange.receiver(),
                "20" + interchange.date(), interchange.time(), interchange.groupControl(), "X", "004010"));
        for (Transaction set : interchange.sets()) {
            append(out, Segment.of("ST", set.type(), set.control()));
            set.body().forEach(segment -> append(out, segment));
            append(out, Segment.of("SE", Integer.toString(set.body().size() + 2), set.control()));
        }
        append(out, Segment.of("GE", Integer.toString(interchange.sets().size()), interchange.groupControl()));
        append(out, Segment.of("IEA", "1", interchange.control()));
        return out.toString();
    }

    private static String pad(String id) {
        return String.format("%-15s", id);
    }

    private static void append(StringBuilder out, Segment segment) {
        out.append(segment.id());
        for (String element : segment.elements()) {
            if (element.contains(SEPARATOR) || element.contains(TERMINATOR)) {
                throw new IllegalArgumentException("A value holds an X12 delimiter: " + element);
            }
            out.append(SEPARATOR).append(element);
        }
        out.append(TERMINATOR).append('\n');
    }

    /** The 997 for a received group. */
    public static String functionalAck(Received received, String control, String date, String time) {
        Interchange got = received.interchange();
        List<Segment> body = new ArrayList<>();
        body.add(Segment.of("AK1", got.functionalCode(), got.groupControl()));
        int accepted = 0;
        for (Transaction set : got.sets()) {
            String error = received.setErrors().getOrDefault(set.control(), "");
            body.add(Segment.of("AK2", set.type(), set.control()));
            if (error.isEmpty() && received.groupError().isEmpty()) {
                accepted++;
                body.add(Segment.of("AK5", "A"));
            } else {
                body.add(error.isEmpty() ? Segment.of("AK5", "R") : Segment.of("AK5", "R", error));
            }
        }
        int count = got.sets().size();
        String included = Integer.toString(received.declaredSets());
        String verdict = accepted == count ? "A" : accepted == 0 ? "R" : "P";
        List<String> ak9 = new ArrayList<>(List.of(verdict, included, Integer.toString(count),
                Integer.toString(accepted)));
        if (!received.groupError().isEmpty()) {
            ak9.add(received.groupError());
        }
        body.add(new Segment("AK9", ak9));
        return write(new Interchange(got.receiver(), got.sender(), date, time, control, "FA",
                Integer.toString(Integer.parseInt(control)), List.of(new Transaction("997", "0001", body))));
    }

    public static String interchangeAck(String badControl, String date, String time, String noteCode) {
        return "TA1*" + badControl + "*" + date + "*" + time + "*R*" + noteCode + "~";
    }
}
