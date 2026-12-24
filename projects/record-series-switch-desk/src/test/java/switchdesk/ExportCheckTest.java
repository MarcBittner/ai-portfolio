package switchdesk;

import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;

class ExportCheckTest {
    static final String HEAD = "id,title,date,access,sha256\n";
    static final String A = "a".repeat(64);
    static final String B = "b".repeat(64);

    @Test
    void findsWhatChangedBetweenTwoExports() {
        var check = ExportCheck.run(
            HEAD + "1,\"Log, tug\",1925,closed," + A + "\n2,Chart,1931,open," + A + "\n3,Map,1931,open," + A + "\n4,Letter,1931,open," + A + "\n",
            HEAD + "1,\"Log, tug\",2025,open," + A.toUpperCase() + "\n2,Chart,1931,open," + B + "\n4,Letter,1931,Open," + A + "\n9,Test,1931,open," + A + "\n");
        assertFalse(check.ready());
        assertEquals(4, check.oldCount());
        assertEquals(1, check.same());
        assertEquals(1, check.missing());
        assertEquals(1, check.extra());
        assertEquals(java.util.List.of(Cause.OPENED, Cause.MISSING, Cause.FILE, Cause.CENTURY, Cause.EXTRA),
            java.util.List.copyOf(check.causes().keySet()), "worst harm first");
    }

    @Test
    void identicalExportsMayMove() {
        String csv = "\uFEFF" + HEAD + "1,Log,1925,closed," + A + "\r\n";
        assertTrue(ExportCheck.run(csv, csv).ready());
    }

    @Test
    void namesTheLineThatIsWrong() {
        String good = HEAD + "1,Log,1925,closed," + A + "\n";
        assertMessage("Old export, line 3", good + "2,Log,1925-02-30,open," + A, good);
        assertMessage("New export, line 2", good, HEAD + "1,Log,1925,secret," + A);
        assertMessage("New export, line 2", good, HEAD + "1,Log,1925,open,abc");
        assertMessage("twice", good + "1,Log,1925,closed," + A, good);
        assertMessage("sha256", "id,title,date,access\n1,Log,1925,open", good);
        assertMessage("no records", HEAD, good);
        assertMessage("empty", "", good);
        assertMessage("Old export", HEAD + "1,\"Log,1925,open," + A, good);
    }

    @Test
    void takesFiveThousandRecordsAndRefusesOneMore() {
        var csv = new StringBuilder(HEAD);
        for (int i = 1; i <= 5000; i++) csv.append(i).append(",Log,1931,open,").append(A).append('\n');
        assertEquals(5000, ExportCheck.run(csv.toString(), csv.toString()).same());
        assertMessage("more than 5000", csv + "5001,Log,1931,open," + A, csv.toString());
    }

    static void assertMessage(String part, String oldCsv, String newCsv) {
        String message = assertThrows(Invalid.class, () -> ExportCheck.run(oldCsv, newCsv)).getMessage();
        assertTrue(message.contains(part), message);
    }
}
