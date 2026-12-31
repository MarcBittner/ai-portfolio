package desk;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.server.ResponseStatusException;

/** Against a real MySQL (DB_URL). */
@SpringBootTest
class LoadTest {

    @Autowired
    Loader loader;

    @Autowired
    JdbcTemplate db;

    private String snapshot(String s) {
        return db.queryForList("SELECT * FROM staff WHERE sandbox = ? ORDER BY sourced_id", s).toString();
    }

    @Test
    void normalFileIsSafeAndSaysWhatChanges() {
        var r = loader.preview(loader.create(), "normal", 10);
        assertTrue(!r.stopped());
        assertEquals(6, r.teachersNew());
        assertEquals(9, r.teachersChanged());
        assertEquals(3, r.accountsOff());
        assertEquals(1, r.gaps().size());
        assertEquals(34, r.evaluationsOpen());
    }

    @Test
    void aPreviewWritesNothing() {
        String s = loader.create(), before = snapshot(s);
        loader.preview(s, "ids-changed", 999);
        assertEquals(before, snapshot(s));
    }

    @Test
    void aStoppedFileIsRefusedAndNothingIsWritten() {
        for (String file : new String[] {"school-missing", "ids-changed"}) {
            String s = loader.create(), before = snapshot(s);
            assertTrue(loader.preview(s, file, 10).stopped());
            var e = assertThrows(ResponseStatusException.class, () -> loader.load(s, file, 10));
            assertEquals(409, e.getStatusCode().value());
            assertEquals(before, snapshot(s));
        }
    }

    @Test
    void theReasonNamesWhatIsWrong() {
        String s = loader.create();
        var missing = loader.preview(s, "school-missing", 10);
        assertEquals(23, missing.accountsOff());
        assertTrue(missing.reasons().get(0).startsWith("West Elementary is not in the file at all: all 20"));
        var ids = loader.preview(s, "ids-changed", 10);
        assertEquals(49, ids.accountsOff());
        assertTrue(ids.reasons().get(0).startsWith("45 of the accounts"));
    }

    @Test
    void theLimitMovesTheVerdict() {
        String s = loader.create();
        assertTrue(loader.preview(s, "school-missing", 22).stopped());
        assertTrue(!loader.preview(s, "school-missing", 23).stopped());
    }

    @Test
    void aSafeFileLoadsOnceAndResetBringsTheFirstVisitBack() {
        String s = loader.create(), before = snapshot(s);
        loader.load(s, "school-missing-corrected", 10);
        var again = loader.preview(s, "school-missing-corrected", 10);
        assertEquals(0, again.accountsOff() + again.teachersNew() + again.teachersChanged());
        loader.reset(s);
        assertEquals(before, snapshot(s));
    }

    @Test
    void visitorsDoNotSeeEachOther() {
        String a = loader.create(), b = loader.create(), before = snapshot(b).replace(b, a);
        loader.load(a, "normal", 10);
        assertEquals(before, snapshot(b).replace(b, a));
    }
}
