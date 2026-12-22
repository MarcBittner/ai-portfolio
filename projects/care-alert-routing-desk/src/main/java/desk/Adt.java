package desk;

import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.util.HashMap;
import java.util.Map;

/** The subset of an HL7 v2 ADT message the desk reads: MSH, PID and PV1. */
public record Adt(String facility, String controlId, String event, String mrn, String family, String given,
                  LocalDate birthDate, String patientClass, LocalDateTime eventAt) {

    static final DateTimeFormatter STAMP = DateTimeFormatter.ofPattern("yyyyMMddHHmm");
    private static final DateTimeFormatter DATE = DateTimeFormatter.BASIC_ISO_DATE;

    public static class BadMessage extends RuntimeException {
        BadMessage(String message) {
            super(message);
        }
    }

    public static Adt parse(String raw) {
        Map<String, String[]> segments = new HashMap<>();
        for (String line : raw.strip().split("\\R|\r")) {
            String[] fields = line.strip().split("\\|", -1);
            segments.putIfAbsent(fields[0], fields);
        }
        String[] msh = segments.get("MSH");
        if (msh == null) throw new BadMessage("No MSH segment, so this is not an HL7 message");
        // MSH-1 is the field separator itself, so MSH-n sits at index n-1.
        String facility = required(msh, 3, "MSH-4 sending facility").toUpperCase();
        String[] type = required(msh, 8, "MSH-9 message type").split("\\^");
        if (type.length < 2 || !type[0].equals("ADT")) throw new BadMessage("MSH-9 is not an ADT message");
        String controlId = required(msh, 9, "MSH-10 control id");
        if (facility.length() > 20 || controlId.length() > 40) throw new BadMessage("MSH-4 or MSH-10 is too long");

        String[] pid = segments.get("PID");
        if (pid == null) throw new BadMessage("No PID segment (patient identity)");
        String[] pv1 = segments.get("PV1");
        if (pv1 == null) throw new BadMessage("No PV1 segment (visit)");
        String[] name = required(pid, 5, "PID-5 patient name").split("\\^");
        if (name.length < 2) throw new BadMessage("PID-5 needs family^given");
        return new Adt(facility, controlId, type[1],
                field(pid, 3).split("\\^", -1)[0],
                name[0].toUpperCase(), name[1].toUpperCase(),
                date(required(pid, 7, "PID-7 birth date")),
                required(pv1, 2, "PV1-2 patient class"),
                stamp(required(msh, 6, "MSH-7 message time")));
    }

    private static String field(String[] segment, int i) {
        return i < segment.length ? segment[i].strip() : "";
    }

    private static String required(String[] segment, int i, String label) {
        String value = field(segment, i);
        if (value.isEmpty()) throw new BadMessage(label + " is empty");
        return value;
    }

    private static LocalDate date(String value) {
        try {
            return LocalDate.parse(value, DATE);
        } catch (DateTimeParseException e) {
            throw new BadMessage("PID-7 birth date is not yyyyMMdd: " + clip(value));
        }
    }

    private static LocalDateTime stamp(String value) {
        try {
            return LocalDateTime.parse(value, STAMP);
        } catch (DateTimeParseException e) {
            throw new BadMessage("MSH-7 message time is not yyyyMMddHHmm: " + clip(value));
        }
    }

    private static String clip(String s) {
        return s.length() > 20 ? s.substring(0, 20) : s;
    }
}
