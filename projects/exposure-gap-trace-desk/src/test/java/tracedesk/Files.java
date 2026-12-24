package tracedesk;

import java.util.HashMap;
import java.util.List;
import java.util.Map;

/** A small set of files for hand-worked cases: one site at +03:00, one at -05:00, two people. */
final class Files {
    static final String ANN = "0412345678", BEN = "2298345678";

    private Files() {}

    static Map<String, String> small(String samples, String results) {
        Map<String, String> f = new HashMap<>();
        f.put("sites.csv", "site,name,utc_offset,lat,lon\nEAST,East,+03:00,24.5,46.2\nWEST,West,-05:00,39.0,-77.0\n");
        f.put("crosswalk.csv", "feed_code,site\nE-1,EAST\nW-1,WEST\n");
        f.put("personnel.xml", """
                <personnel>
                  <segment id="1" person="0412345678" born="1988-04-12" site="EAST" from="2019-03-12" to="2019-03-20"/>
                  <segment id="2" person="2298345678" born="1988-04-12" site="WEST" from="2019-03-12" to="2019-03-20"/>
                </personnel>
                """);
        f.put("samples.json", samples);
        f.put("results.hl7", results);
        return f;
    }

    static String batch(String id, int count, String... samples) {
        return "{\"batch\":\"" + id + "\",\"count\":" + count + ",\"samples\":[" + String.join(",", samples) + "]}";
    }

    static String sample(String id, int version, String feed, String taken, double value) {
        boolean west = feed.startsWith("W");
        return "{\"id\":\"" + id + "\",\"version\":" + version + ",\"site\":\"" + feed + "\",\"taken\":\"" + taken + "\",\"agent\":\"Dust\",\"value\":" + value
                + ",\"unit\":\"ug/m3\",\"limit\":65,\"lat\":" + (west ? "39.01,\"lon\":-77.01}" : "24.51,\"lon\":46.21}");
    }

    static String lab(String id, String person) {
        return "MSH|^~\\&|LAB|F|REC|HUB|20190315080000+0000||ORU^R01^ORU_R01|" + id + "|P|2.5.1\rPID|1||" + person + "^^^PERSONNEL^NI||X^Y||19880412|U\r"
                + "OBR|1||" + id + "|1^Lead^LN|||20190315080000+0000\rOBX|1|NM|1^Lead^LN||3.1|ug/dL|0-5|N|||F\r";
    }

    static Trace trace(List<String> batches, String results) {
        return new Trace(Reader.read(small("[" + String.join(",", batches) + "]", results)));
    }
}
