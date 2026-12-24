package switchdesk;

import java.nio.charset.Charset;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;

/** Names the difference between two answers. It knows no loading rule, so a wrong rule cannot hide its own mistakes. */
final class Compare {
    private static final Charset CP1252 = Charset.forName("windows-1252");
    private static final List<Charset> CHARSETS = List.of(CP1252, StandardCharsets.UTF_8, StandardCharsets.ISO_8859_1);

    private Compare() {}

    static List<Difference> differences(Answer was, Answer now) {
        var found = described(was, now);
        if (!was.sha256().equalsIgnoreCase(now.sha256())) {
            int at = !found.isEmpty() && found.getFirst().cause() == Cause.OPENED ? 1 : 0;
            found.add(at, new Difference(was.id(), Cause.FILE, Hash.brief(was.sha256()), Hash.brief(now.sha256())));
        }
        return found;
    }

    /** Everything but the file, for callers that hold the bytes and can say more about them. */
    static List<Difference> described(Answer was, Answer now) {
        var found = new ArrayList<Difference>();
        if (was.access() != now.access()) {
            var cause = now.access().compareTo(was.access()) < 0 ? Cause.OPENED : Cause.CLOSED_OFF;
            found.add(new Difference(was.id(), cause, label(was.access()), label(now.access())));
        }
        if (!was.date().equals(now.date())) {
            found.add(new Difference(was.id(), sameButCentury(was.date(), now.date()) ? Cause.CENTURY : Cause.DATE, was.date(), now.date()));
        }
        if (!was.title().equals(now.title())) {
            found.add(new Difference(was.id(), titleCause(was.title(), now.title()), was.title(), now.title()));
        }
        return found;
    }

    static String label(Access access) {
        return switch (access) {
            case OPEN -> "open";
            case PART -> "partly closed";
            case CLOSED -> "closed";
        };
    }

    private static boolean sameButCentury(String was, String now) {
        return was.length() >= 4 && now.length() >= 4 && was.substring(2).equals(now.substring(2));
    }

    private static Cause titleCause(String was, String now) {
        if (now.indexOf('\uFFFD') >= 0 && was.indexOf('\uFFFD') < 0) return Cause.TITLE_CHARS;
        for (var written : CHARSETS) {
            for (var read : CHARSETS) {
                if (new String(was.getBytes(written), read).equals(now)) return Cause.TITLE_CHARS;
            }
        }
        return !now.isBlank() && was.startsWith(now) ? Cause.TITLE_CUT : Cause.TITLE;
    }
}
