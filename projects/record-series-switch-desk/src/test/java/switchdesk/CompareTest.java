package switchdesk;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;
import org.junit.jupiter.api.Test;

class CompareTest {
    static final String A = "a".repeat(64);
    static final String B = "b".repeat(64);

    static Answer answer(String title, String date, Access access, String sha) {
        return new Answer("HP-000001", title, date, access, sha);
    }

    static List<Cause> causes(Answer oldAnswer, Answer newAnswer) {
        return Compare.differences(oldAnswer, newAnswer).stream().map(Difference::cause).toList();
    }

    @Test
    void equalAnswersHaveNoDifference() {
        assertEquals(List.of(), causes(answer("Log", "1931-04", Access.PART, A), answer("Log", "1931-04", Access.PART, A)));
    }

    @Test
    void anyStepTowardsThePublicIsAnExposure() {
        var closed = answer("Log", "1931", Access.CLOSED, A);
        var part = answer("Log", "1931", Access.PART, A);
        var open = answer("Log", "1931", Access.OPEN, A);
        assertEquals(List.of(Cause.OPENED), causes(closed, open));
        assertEquals(List.of(Cause.OPENED), causes(closed, part));
        assertEquals(List.of(Cause.OPENED), causes(part, open));
        assertEquals(List.of(Cause.CLOSED_OFF), causes(open, closed));
    }

    @Test
    void aWholeCenturyIsToldApartFromAnyOtherDateChange() {
        assertEquals(List.of(Cause.CENTURY), causes(answer("L", "1925-03-12", Access.OPEN, A), answer("L", "2025-03-12", Access.OPEN, A)));
        assertEquals(List.of(Cause.CENTURY), causes(answer("L", "1898~", Access.OPEN, A), answer("L", "1998~", Access.OPEN, A)));
        assertEquals(List.of(Cause.DATE), causes(answer("L", "1925-03-12", Access.OPEN, A), answer("L", "2025-03-13", Access.OPEN, A)));
        assertEquals(List.of(Cause.DATE), causes(answer("L", "1943~", Access.OPEN, A), answer("L", "1943", Access.OPEN, A)));
    }

    @Test
    void titleDamageIsNamedByHowItHappened() {
        // 0x92 is a curly apostrophe in Windows-1252 and an invisible control code in ISO-8859-1.
        assertEquals(List.of(Cause.TITLE_CHARS), causes(answer("Pilot’s log", "1931", Access.OPEN, A), answer("Pilot\u0092s log", "1931", Access.OPEN, A)));
        assertEquals(List.of(Cause.TITLE_CHARS), causes(answer("Pilot’s log", "1931", Access.OPEN, A), answer("Pilotâ€™s log", "1931", Access.OPEN, A)));
        assertEquals(List.of(Cause.TITLE_CHARS), causes(answer("Señal", "1931", Access.OPEN, A), answer("Se\uFFFDal", "1931", Access.OPEN, A)));
        assertEquals(List.of(Cause.TITLE_CUT), causes(answer("Casualty report, tug Osprey", "1931", Access.OPEN, A), answer("Casualty report", "1931", Access.OPEN, A)));
        assertEquals(List.of(Cause.TITLE), causes(answer("Tug Osprey", "1931", Access.OPEN, A), answer("Tug Heron", "1931", Access.OPEN, A)));
    }

    @Test
    void oneRecordCanDifferInEveryField() {
        assertEquals(List.of(Cause.OPENED, Cause.FILE, Cause.CENTURY, Cause.TITLE),
            causes(answer("X", "1925", Access.CLOSED, A), answer("Y", "2025", Access.OPEN, B)));
    }
}
