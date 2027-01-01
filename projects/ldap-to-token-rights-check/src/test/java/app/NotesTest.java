package app;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import app.map.CodeMap;
import app.map.MapReader;
import app.notes.Notes;
import java.util.List;
import org.junit.jupiter.api.Test;

class NotesTest {
    static final CodeMap MAP = MapReader.read(Fixtures.HOME);

    @Test
    void keepsOnlySentencesThatPointAtALineTheReaderKnows() {
        CodeMap.Check real = MAP.checks().get(0);
        String piece = MAP.pieces("ldap").get(0).name();
        Notes.Checked checked = Notes.check(MAP, "ldap", List.of(
                new Notes.Claim(piece, "Real line.", real.file(), real.line()),
                new Notes.Claim(piece, "No such file.", "claims/web/Nothing.java", 3),
                new Notes.Claim(piece, "Line past the end.", real.file(), 9999),
                new Notes.Claim("A piece that does not exist", "Text.", real.file(), real.line())));
        assertEquals(1, checked.kept().size());
        assertEquals(3, checked.dropped());
    }

    @Test
    void worksWithoutAModelAndSaysWhoWroteTheNotes() {
        Notes.Written written = new Notes(null).write(MAP, "ldap");
        assertFalse(written.notes().isEmpty());
        assertTrue(written.source().startsWith("Recorded") || written.source().startsWith("Written by rules"));
    }

    @Test
    void anUnreachableGatewayFallsBackToRules() {
        Notes.Written written = new Notes("http://127.0.0.1:1").write(MAP, "ldap");
        assertEquals("Written by rules", written.source());
        assertFalse(written.notes().isEmpty());
    }

    @Test
    void theRecordedAnswersStillPointAtKnownLines() {
        for (String upgrade : CodeMap.UPGRADES) {
            Notes.Written written = new Notes(null).write(MAP, upgrade);
            assertEquals("Recorded answer of a Claude model", written.source(), upgrade);
            assertEquals(0, written.dropped(), upgrade);
        }
    }
}
