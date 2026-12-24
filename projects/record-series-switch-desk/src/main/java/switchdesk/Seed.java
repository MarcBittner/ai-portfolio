package switchdesk;

import java.nio.charset.Charset;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Random;
import java.util.Set;

/**
 * Invented records. Planted in the 240 pilot files, by position:
 * 1 to 17 are from 1898 to 1929 (6 before 1900), W codes 12, curly quotes 14, text files 26 (every ninth),
 * 75-year records 4 early (open by now) and 6 late (still closed), 2 files damaged before the move.
 */
final class Seed {
    static final String DAMAGED_WITH_GOOD_SPARE = "HP-000087";
    static final String DAMAGED_BOTH = "HP-000144";

    private static final int[] EARLY = {1898, 1898, 1899, 1899, 1899, 1899, 1902, 1904, 1907, 1911, 1913, 1916, 1919, 1921, 1924, 1927, 1929};
    private static final Set<Integer> WITHDRAWN = Set.of(23, 41, 58, 66, 79, 93, 104, 118, 137, 149, 162, 181);
    private static final Set<Integer> CURLY = Set.of(21, 34, 47, 55, 71, 88, 97, 111, 126, 140, 153, 171, 190, 203);
    private static final Set<Integer> ACCENTED = Set.of(28, 52, 83, 120, 165, 198);
    private static final Set<Integer> CLOSED_75 = Set.of(5, 8, 13, 16, 210, 214, 219, 225, 231, 236);
    private static final String[] KINDS = {"Pilot log", "Casualty report", "Survey of damage", "Master's protest", "Boarding record", "Letter to the pilot board"};
    private static final String[] VESSELS = {"schooner Adela Finch", "steamer Corinth Star", "tug Osprey", "barque Long Meadow", "collier Tamsin", "ferry Halcyon", "lightship No. 14", "trawler Brightwater", "steamer Northing"};
    private static final String[] PORTS = {"Port Merrow", "Gannet Bar", "Saltby Reach", "Cold Harbor Point", "Wickham Sound"};
    private static final Charset CP1252 = Charset.forName("windows-1252");

    private Seed() {}

    static void fill(Desk desk) {
        pilotFiles(desk);
        leveePhotographs(desk);
        seedLetters(desk);
    }

    private static void pilotFiles(Desk desk) {
        var random = new Random(84);
        var rows = new ArrayList<OldRow>();
        for (int i = 1; i <= 240; i++) {
            int year = i <= EARLY.length ? EARLY[i - 1] : 1931 + (i - 18) * 32 / 223;
            String kind = KINDS[i % KINDS.length];
            String vessel = VESSELS[(i * 5) % VESSELS.length];
            String title = kind + ", " + vessel + ", " + PORTS[(i * 3) % PORTS.length];
            if (CURLY.contains(i)) title = "Pilot’s account of the “" + vessel.substring(vessel.indexOf(' ') + 1) + "” – " + PORTS[i % PORTS.length];
            if (ACCENTED.contains(i)) title = kind + ", steamer Señora del Mar, café wharf, " + PORTS[i % PORTS.length];
            String code = WITHDRAWN.contains(i) ? "W" : CLOSED_75.contains(i) ? "Y" : i % 19 == 0 ? "C" : i % 13 == 0 ? "P" : "O";
            String id = "HP-%06d".formatted(i);
            boolean text = i % 9 == 0;
            byte[] file = text ? transcript(title, year) : scan(random);
            byte[] spare = file.clone();
            String sha = Hash.sha256(file);
            if (id.equals(DAMAGED_WITH_GOOD_SPARE) || id.equals(DAMAGED_BOTH)) file = damaged(file, 60);
            if (id.equals(DAMAGED_BOTH)) spare = damaged(spare, 90);
            boolean dayKnown = i % 4 != 0;
            rows.add(new OldRow(id, "HP", title.getBytes(CP1252), "%02d".formatted(year % 100), i % 7 == 0 ? "" : "%02d".formatted(1 + i % 12),
                i % 7 != 0 && dayKnown ? "%02d".formatted(1 + i % 28) : "", i % 7 == 0, code, id.toLowerCase() + (text ? ".txt" : ".tif"), file, sha, spare, 1));
        }
        desk.addSeries(new Series("HP", "Harbor pilot and vessel casualty files", 1898, 1962), rows,
            new Rules(Rules.Text.ISO_8859_1, Rules.Year.PIVOT_30, Rules.Files.TEXT,
                Map.of("O", "OPEN", "P", "PART", "C", "CLOSED", "Y", "YEARS_75")), 240);
    }

    private static void leveePhotographs(Desk desk) {
        var random = new Random(85);
        var rows = new ArrayList<OldRow>();
        for (int i = 1; i <= 96; i++) {
            byte[] file = scan(random);
            String id = "LS-%06d".formatted(i);
            rows.add(new OldRow(id, "LS", ("Levee section " + (100 + i) + ", view upstream, " + PORTS[i % PORTS.length]).getBytes(CP1252),
                "%02d".formatted(34 + (i - 1) * 18 / 96), "%02d".formatted(1 + i % 12), "", false, i % 17 == 0 ? "P" : "O",
                id.toLowerCase() + ".tif", file, Hash.sha256(file), file, 1));
        }
        desk.addSeries(new Series("LS", "Levee survey photographs", 1934, 1951), rows, goodRules(Rules.Year.SERIES_START), 96);
    }

    private static void seedLetters(Desk desk) {
        var rows = new ArrayList<OldRow>();
        for (int i = 1; i <= 60; i++) {
            int year = 1971 + (i - 1) * 34 / 60;
            String title = "Letter on seed inspection, district " + (1 + i % 9);
            byte[] file = transcript(title, year);
            String id = "SI-%06d".formatted(i);
            rows.add(new OldRow(id, "SI", title.getBytes(CP1252), "%02d".formatted(year % 100), "%02d".formatted(1 + i % 12),
                "%02d".formatted(1 + i % 28), false, i % 11 == 0 ? "P" : "O", id.toLowerCase() + ".txt", file, Hash.sha256(file), file, 1));
        }
        desk.addSeries(new Series("SI", "Seed inspection correspondence", 1971, 2004), rows, goodRules(Rules.Year.PIVOT_30), 40);
    }

    private static Rules goodRules(Rules.Year year) {
        return new Rules(Rules.Text.WINDOWS_1252, year, Rules.Files.BINARY, Map.of("O", "OPEN", "P", "PART", "C", "CLOSED", "Y", "YEARS_75"));
    }

    private static byte[] transcript(String title, int year) {
        return String.join("\r\n", List.of("TRANSCRIPT", title, "Year " + year, "", "Tide, wind and draught as entered by the watch.",
            "Read against the original and found correct.", "")).getBytes(StandardCharsets.UTF_8);
    }

    private static byte[] scan(Random random) {
        byte[] body = new byte[512];
        random.nextBytes(body);
        System.arraycopy(new byte[] {'I', 'I', 42, 0}, 0, body, 0, 4);
        return body;
    }

    private static byte[] damaged(byte[] file, int at) {
        byte[] out = file.clone();
        for (int i = at; i < at + 6; i++) out[i] ^= 0x20;
        return out;
    }
}
