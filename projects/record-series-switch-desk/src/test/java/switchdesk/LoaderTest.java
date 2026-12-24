package switchdesk;

import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.nio.charset.Charset;
import java.nio.charset.StandardCharsets;
import java.util.Map;
import org.junit.jupiter.api.Test;

class LoaderTest {
    static final Series SERIES = new Series("HP", "Pilot files", 1898, 1962);
    static final int NOW = 2027;
    static final Charset CP1252 = Charset.forName("windows-1252");
    static final Rules START = new Rules(Rules.Text.ISO_8859_1, Rules.Year.PIVOT_30, Rules.Files.TEXT,
        Map.of("O", "OPEN", "P", "PART", "C", "CLOSED", "Y", "YEARS_75"));

    static OldRow row(String title, String yy, String code, byte[] file) {
        return new OldRow("HP-000001", "HP", title.getBytes(CP1252), yy, "", "", false, code, "f.txt",
            file, Hash.sha256(file), null, 1);
    }

    static NewRow load(OldRow row, Rules rules) {
        return Loader.load(row, SERIES, rules, null);
    }

    @Test
    void theOldSystemReadsTwoDigitYearsFromTheStartOfTheSeries() {
        assertEquals("1898", OldSystem.answer(row("x", "98", "O", new byte[1]), SERIES, NOW).date());
        assertEquals("1925", OldSystem.answer(row("x", "25", "O", new byte[1]), SERIES, NOW).date());
        assertEquals("1997", OldSystem.answer(row("x", "97", "O", new byte[1]), SERIES, NOW).date());
    }

    @Test
    void eachYearRuleGivesTheYearWorkedOutByHand() {
        var r1898 = row("x", "98", "O", new byte[1]);
        var r1925 = row("x", "25", "O", new byte[1]);
        var r1931 = row("x", "31", "O", new byte[1]);
        assertEquals("1998", load(r1898, START).date());
        assertEquals("2025", load(r1925, START).date());
        assertEquals("1931", load(r1931, START).date());
        var all19 = START.withYear(Rules.Year.ALWAYS_19);
        assertEquals("1998", load(r1898, all19).date());
        assertEquals("1925", load(r1925, all19).date());
        var bySeries = START.withYear(Rules.Year.SERIES_START);
        assertEquals("1898", load(r1898, bySeries).date());
        assertEquals("1925", load(r1925, bySeries).date());
    }

    @Test
    void aCodeNobodyMappedLoadsAsOpen() {
        var withdrawn = row("x", "31", "W", new byte[1]);
        assertEquals(Access.CLOSED, OldSystem.answer(withdrawn, SERIES, NOW).access());
        assertEquals(Access.OPEN, NewSystem.answer(load(withdrawn, START), NOW).access());
        assertEquals(Access.CLOSED, NewSystem.answer(load(withdrawn, START.withCode("W", "CLOSED")), NOW).access());
    }

    @Test
    void aWrongCenturyAlsoKeepsASeventyFiveYearRecordClosed() {
        var row = row("x", "25", "Y", new byte[1]); // 1925 + 75 = 2000, open since 2001
        assertEquals(Access.OPEN, OldSystem.answer(row, SERIES, NOW).access());
        assertEquals(Access.CLOSED, NewSystem.answer(load(row, START), NOW).access());
        assertEquals(Access.OPEN, NewSystem.answer(load(row, START.withYear(Rules.Year.SERIES_START)), NOW).access());
    }

    @Test
    void seventyFiveYearRuleOpensOnTheFirstOfJanuaryAfter() {
        var row = row("x", "51", "Y", new byte[1]); // 1951 + 75 = 2026
        assertEquals(Access.CLOSED, OldSystem.answer(row, SERIES, 2026).access());
        assertEquals(Access.OPEN, OldSystem.answer(row, SERIES, 2027).access());
    }

    @Test
    void textTransferRewritesLineEndsInTextFilesOnly() {
        byte[] body = "one\r\ntwo\r\n".getBytes(StandardCharsets.US_ASCII);
        assertArrayEquals("one\ntwo\n".getBytes(StandardCharsets.US_ASCII), load(row("x", "31", "O", body), START).file());
        assertArrayEquals(body, load(row("x", "31", "O", body), START.withFiles(Rules.Files.BINARY)).file());
        var image = new OldRow("HP-000001", "HP", new byte[] {'x'}, "31", "", "", false, "O", "f.tif", body, Hash.sha256(body), null, 1);
        assertArrayEquals(body, load(image, START).file());
    }

    @Test
    void theOldSystemRefusesWhatItCannotStore() {
        assertEquals("ř", assertThrows(CannotStore.class, () -> OldSystem.encodeTitle("Dvořák")).what());
        assertEquals("Señal ’", new String(OldSystem.encodeTitle("Señal ’"), CP1252));
        assertThrows(CannotStore.class, () -> OldSystem.encodeTitle("x".repeat(OldSystem.TITLE_BYTES + 1)));
        assertEquals("98", OldSystem.encodeDate("1898", SERIES).yy());
        assertThrows(CannotStore.class, () -> OldSystem.encodeDate("1897", SERIES));
        assertThrows(CannotStore.class, () -> OldSystem.encodeDate("1998", SERIES)); // 98 already means 1898
    }

    @Test
    void impossibleDatesAreRefused() {
        for (String bad : new String[] {"1931-02-29", "1931-13", "31", "1931-4", "", "1931?"}) {
            assertThrows(Invalid.class, () -> Dates.parse(bad), bad);
        }
        assertEquals("1932-02-29~", Dates.parse("1932-02-29~").text());
    }
}
