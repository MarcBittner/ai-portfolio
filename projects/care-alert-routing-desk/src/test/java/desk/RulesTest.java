package desk;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

class RulesTest {
    @Test
    void thirdEmergencyDischargeInNinetyDaysIsUrgent() {
        assertEquals("Soon", Rules.decide("A03", "E", false, 1).orElseThrow().urgency());
        assertEquals("Now", Rules.decide("A03", "E", false, 2).orElseThrow().urgency());
    }

    @Test
    void demographicUpdatesRaiseNoAlert() {
        assertTrue(Rules.decide("A08", "I", false, 0).isEmpty());
    }

    @Test
    void parserNamesTheFieldThatIsWrong() {
        String raw = Desk.message("MERCY", "X1", "A03", "202601021230", "M1", "DOE^JO", "02/03/1980", "E");
        var e = assertThrows(Adt.BadMessage.class, () -> Adt.parse(raw));
        assertTrue(e.getMessage().startsWith("PID-7"), e.getMessage());
    }

    @Test
    void parserReadsCarriageReturnSeparatedSegments() {
        String raw = Desk.message("mercy", "X2", "A01", "202601021230", "M1^^^MR", "Doe^Jo", "19800203", "I");
        Adt adt = Adt.parse(raw.replace("\n", "\r"));
        assertEquals("MERCY", adt.facility());
        assertEquals("M1", adt.mrn());
        assertEquals("DOE", adt.family());
    }
}
