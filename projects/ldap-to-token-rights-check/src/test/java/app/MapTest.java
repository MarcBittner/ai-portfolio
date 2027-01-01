package app;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import app.map.CodeMap;
import app.map.MapReader;
import java.nio.file.Path;
import java.util.Set;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class MapTest {
    private static boolean touches(CodeMap map, String entry, String table, boolean write) {
        return map.access().stream().anyMatch(a -> a.entry().equals(entry) && a.table().equals(table) && a.write() == write);
    }

    @Test
    void readsTablesPartsAndChecksFromTheCode() {
        CodeMap map = MapReader.read(Fixtures.HOME);
        assertEquals(8, map.tables().size());
        assertTrue(touches(map, "claims.web.ClaimHandler#view", "claims", false));
        assertTrue(touches(map, "claims.web.ClaimHandler#view", "policies", false));
        assertTrue(touches(map, "claims.web.PaymentHandler#approve", "payments", true));
        assertTrue(touches(map, "claims.web.PaymentHandler#approve", "audit_log", true), "through the shared library");
        assertTrue(touches(map, "claims.batch.NightlyPosting#run", "ledger_entries", true));
        assertTrue(map.checks().stream().anyMatch(c -> c.file().equals("claims/web/PaymentHandler.java")));
    }

    @Test
    void marksTheNightlyJobAsNotOnTheHandedOverListAndReachedByTheChange() {
        CodeMap map = MapReader.read(Fixtures.HOME);
        CodeMap.Part batch = map.part("claims.batch");
        assertFalse(batch.listed());
        assertTrue(map.part("claims.web").listed());
        assertTrue(map.reach("ldap").files().contains("claims/batch/NightlyPosting.java"));
        assertTrue(map.reach("ldap").files().contains("claims/common/Security.java"));
        assertFalse(map.reach("driver").files().contains("claims/common/Security.java"));
        assertTrue(map.reach("driver").files().contains("claims/web/ReportHandler.java"));
    }

    @Test
    void listsWhatItCannotReadInsteadOfGuessing() {
        CodeMap map = MapReader.read(Fixtures.HOME);
        Set<String> files = map.notRead().stream().map(CodeMap.NotRead::file).collect(java.util.stream.Collectors.toSet());
        assertEquals(Set.of("claims/batch/NightlyPosting.java", "claims/feed/EstimateHandler.java"), files);
    }

    @Test
    void theMapFollowsTheSource(@TempDir Path temp) throws Exception {
        Path home = Fixtures.copy(temp);
        Fixtures.edit(home.resolve("claims-app/src/claims/web/ReserveHandler.java"),
                "Audit.write(db, who, \"reserve on \" + id);",
                "db.prepareStatement(\"UPDATE estimates SET shop = 'x'\").close();");
        CodeMap map = MapReader.read(home);
        assertTrue(touches(map, "claims.web.ReserveHandler#set", "estimates", true));
        assertFalse(touches(map, "claims.web.ReserveHandler#set", "audit_log", true));

        Fixtures.edit(home.resolve("claims-app/config/jobs.xml"), "<job ", "<!-- job ");
        Fixtures.edit(home.resolve("claims-app/config/jobs.xml"), "action=\"Run nightly payment posting\"/>",
                "action=\"Run nightly payment posting\"/ -->");
        assertTrue(MapReader.read(home).entries().stream().noneMatch(e -> e.kind().equals("job")));
    }

    @Test
    void piecesPutTheGroupMappingAndSignInClassFirst() {
        CodeMap map = MapReader.read(Fixtures.HOME);
        var pieces = map.pieces("ldap");
        assertEquals("Group mapping", pieces.get(0).name());
        assertEquals("Sign-in class", pieces.get(1).name());
        assertTrue(pieces.stream().anyMatch(p -> p.name().equals("Nightly job") && p.risk().equals("High")
                && p.after().contains("Sign-in class")));
        assertTrue(map.pieces("driver").size() != pieces.size()
                || !map.pieces("driver").get(0).name().equals(pieces.get(0).name()));
    }
}
