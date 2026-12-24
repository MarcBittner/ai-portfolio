package switchdesk;

import java.time.DateTimeException;
import java.time.LocalDate;
import java.util.regex.Pattern;

/** Archival dates: a year, a month or a day, with a trailing ~ for "about". */
final class Dates {
    private static final Pattern FORM = Pattern.compile("(\\d{4})(?:-(\\d{2})(?:-(\\d{2}))?)?(~?)");

    private Dates() {}

    record Parsed(int year, String month, String day, boolean about) {
        String text() {
            return Dates.text(year, month, day, about);
        }
    }

    static Parsed parse(String text) {
        var m = FORM.matcher(text == null ? "" : text.strip());
        if (!m.matches()) throw new Invalid("\"" + text + "\" is not a date. Use 1931, 1931-04 or 1931-04-12, with ~ at the end for \"about\".");
        String month = m.group(2) == null ? "" : m.group(2);
        String day = m.group(3) == null ? "" : m.group(3);
        try {
            LocalDate.of(Integer.parseInt(m.group(1)), month.isEmpty() ? 1 : Integer.parseInt(month), day.isEmpty() ? 1 : Integer.parseInt(day));
        } catch (DateTimeException e) {
            throw new Invalid("\"" + text + "\" is not a day in the calendar.");
        }
        return new Parsed(Integer.parseInt(m.group(1)), month, day, !m.group(4).isEmpty());
    }

    static String text(int year, String month, String day, boolean about) {
        return "%04d".formatted(year) + (month.isEmpty() ? "" : "-" + month) + (day.isEmpty() ? "" : "-" + day) + (about ? "~" : "");
    }
}
