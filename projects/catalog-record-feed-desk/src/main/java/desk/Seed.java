package desk;

import java.util.ArrayList;
import java.util.List;

/** Invented catalog traffic: a normal day, then an upstream release that changes two fields. */
final class Seed {
    record Message(String sentAt, String payload) {}

    private static final String[][] WORKS = {
        {"Survey of the lower river, sheet 4", "Adela Fenwick", "1871", "map", "Rivers|Surveying"},
        {"Letters from a lighthouse keeper", "Tobias Marr", "1894", "manuscript", "Lighthouses|Correspondence"},
        {"Harbor soundings and tide tables", "Coastal Survey Office", "1902", "book", "Harbors|Tides"},
        {"Songs of the canal boatmen", "Ines Calloway", "1933", "sound recording", "Folk music|Canals"},
        {"Plan of the market district", "R. Okonjo", "1888", "map", "City planning"},
        {"A grammar of bird calls", "Hollis Penrose", "1921", "book", "Birds|Field recording"},
        {"Bridge construction photographs", "Vera Lindqvist", "1909", "photograph", "Bridges"},
        {"Weather diary of a hill farm", "Samuel Ashby", "1866", "manuscript", "Weather|Farming"},
        {"Posters for the winter fair", "Municipal Print Shop", "1938", "poster", "Fairs"},
        {"Railway guide to the northern valleys", "M. Duquesne", "1899", "book", "Railroads|Travel"},
    };

    static List<Message> normalDay() {
        List<Message> out = new ArrayList<>();
        for (int i = 0; i < WORKS.length; i++) {
            out.add(new Message("09:" + String.format("%02d", 10 + i), oldShape(i, 1, WORKS[i][0])));
        }
        return out;
    }

    static List<Message> afterRelease() {
        List<Message> out = new ArrayList<>();
        String[] corrected = {
            "Survey of the lower river, sheet 4 (revised channel)",
            "Letters from a lighthouse keeper, 1891 to 1894",
            "Harbor soundings and tide tables, second printing",
            "Songs of the canal boatmen, with transcriptions",
        };
        for (int i = 0; i < corrected.length; i++) {
            out.add(new Message("14:0" + (6 + i % 4), newShape(id(i), 2, corrected[i], WORKS[i][1], WORKS[i][2],
                    WORKS[i][3], WORKS[i][4])));
        }
        String[][] added = {
            {"C-2001", "Flood marks on the old mill wall", "Petra Vance", "1913", "photograph", "Floods|Mills"},
            {"C-2002", "Atlas of orchard parcels", "County Recorder", "1879", "map", "Orchards|Land use"},
            {"C-2003", "Night school reading lists", "Free Library Society", "1925", "book", "Adult education"},
            {"C-2004", "Field notes on salt marshes", "Juno Abernathy", "1931", "manuscript", "Marshes|Birds"},
            {"C-2005", "Ferry timetable broadside", "Harbor Ferry Company", "1884", "poster", "Ferries|Harbors"},
        };
        for (int i = 0; i < added.length; i++) {
            String[] a = added[i];
            out.add(new Message("14:1" + i, newShape(a[0], 1, a[1], a[2], a[3], a[4], a[5])));
        }
        out.add(new Message("14:16", newShape("C-2006", 1, "", "Unknown photographer", "1910", "photograph",
                "Bridges")));
        out.add(new Message("14:17", newShape(id(6), 2, "Bridge construction photographs, set A", WORKS[6][1],
                WORKS[6][2], WORKS[6][3], WORKS[6][4])));
        out.add(new Message("14:31", oldShape(6, 3, "Bridge construction photographs, sets A and B")));
        return out;
    }

    private static String id(int i) {
        return "C-" + (1001 + i);
    }

    private static String oldShape(int i, int revision, String title) {
        String[] w = WORKS[i];
        return """
                {"recordId":"%s","revision":%d,"title":"%s","contributor":"%s","issued":"%s","format":"%s",\
                "subjects":["%s"],"collection":"Regional history"}"""
                .formatted(id(i), revision, title, w[1], w[2], w[3], w[4].replace("|", "\",\""));
    }

    private static String newShape(String recordId, int revision, String title, String contributor, String year,
            String format, String subjects) {
        String terms = String.join(",", java.util.Arrays.stream(subjects.split("\\|"))
                .map(s -> "{\"term\":\"" + s + "\",\"vocabulary\":\"local\"}").toList());
        return """
                {"recordId":"%s","revision":%d,"title":"%s","contributor":"%s","dateIssued":"%s","format":"%s",\
                "subjects":[%s],"collection":"Regional history"}"""
                .formatted(recordId, revision, title, contributor, year, format, terms);
    }
}
