package switchdesk;

import java.nio.ByteBuffer;
import java.nio.CharBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.Charset;
import java.util.Map;

/** How the old system reads and writes its own rows. The desk treats this as the truth about what staff and readers rely on. */
final class OldSystem {
    static final int TITLE_BYTES = 120;
    static final Map<String, String> CODES = new java.util.TreeMap<>(Map.of(
        "O", "Open", "P", "Partly closed", "C", "Closed", "W", "Withdrawn, closed until reviewed",
        "Y", "Closed for 75 years", "S", "Staff only"));
    private static final Charset CP1252 = Charset.forName("windows-1252");

    private OldSystem() {}

    record StoredDate(String yy, String month, String day, boolean about) {}

    static Answer answer(OldRow row, Series series, int thisYear) {
        int year = year(row.yy(), series);
        var access = switch (row.code()) {
            case "O" -> Access.OPEN;
            case "P" -> Access.PART;
            case "Y" -> thisYear > year + 75 ? Access.OPEN : Access.CLOSED;
            default -> Access.CLOSED;
        };
        return new Answer(row.id(), new String(row.title(), CP1252).stripTrailing(),
            Dates.text(year, row.month(), row.day(), row.about()), access, row.recordedSha256());
    }

    static int year(String yy, Series series) {
        int two = Integer.parseInt(yy);
        return series.from() + Math.floorMod(two - series.from(), 100);
    }

    static byte[] encodeTitle(String title) {
        for (int i = 0; i < title.length(); i = title.offsetByCodePoints(i, 1)) {
            String letter = Character.toString(title.codePointAt(i));
            if (!CP1252.newEncoder().canEncode(letter)) {
                throw new CannotStore(letter, "The old system has no way to store the character \"" + letter + "\" in the title.");
            }
        }
        try {
            ByteBuffer out = CP1252.newEncoder().encode(CharBuffer.wrap(title));
            byte[] bytes = new byte[out.remaining()];
            out.get(bytes);
            if (bytes.length > TITLE_BYTES) {
                throw new CannotStore("length", "The old system cuts titles after " + TITLE_BYTES + " characters. This one has " + bytes.length + ".");
            }
            return bytes;
        } catch (CharacterCodingException e) {
            throw new IllegalStateException(e);
        }
    }

    static StoredDate encodeDate(String text, Series series) {
        var date = Dates.parse(text);
        if (date.year() < series.from() || date.year() > series.from() + 99) {
            throw new CannotStore(text, "The old system keeps two-digit years, and for this series they mean "
                + series.from() + " to " + (series.from() + 99) + ". It cannot store " + date.year() + ".");
        }
        return new StoredDate("%02d".formatted(date.year() % 100), date.month(), date.day(), date.about());
    }
}
