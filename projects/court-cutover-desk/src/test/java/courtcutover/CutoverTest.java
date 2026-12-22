package courtcutover;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.util.List;
import java.util.Map;
import java.util.Set;
import org.junit.jupiter.api.Test;

class CutoverTest {
    private static final Set<String> ALL = Set.of("crosswalk", "duplicates", "dates", "orphans");

    private static Map<?, ?> report(Set<String> fixes) throws Exception {
        try (var c = new Conversion(fixes)) {
            return c.report();
        }
    }

    private static List<Integer> counts(Map<?, ?> report) {
        return ((List<?>) report.get("checks")).stream().map(c -> (Integer) ((Map<?, ?>) c).get("count")).toList();
    }

    @Test
    void everyPlantedFaultIsFoundAndBlocksTheLoad() throws Exception {
        var r = report(Set.of());
        assertEquals(List.of(14, 3, 4, 4, 6), counts(r));
        assertEquals(false, r.get("ready"));
    }

    @Test
    void afterTheFixesEveryRowAndCentIsAccountedFor() throws Exception {
        var r = report(ALL);
        assertEquals(true, r.get("ready"));
        var t = (Map<?, ?>) r.get("totals");
        assertEquals((long) (int) t.get("source"), (long) t.get("loadable") + (int) t.get("merged") + (long) t.get("held"));
        assertEquals(3, t.get("merged"));
        long merged = LegacyExtract.cases().stream().filter(c -> c.rowId() > 240).mapToLong(LegacyExtract.Case::balanceCents).sum();
        assertEquals(merged, t.get("mergedBalanceCents"));
    }

    @Test
    void theShippedRuleSettingsPassTheTestPlan() {
        assertEquals(5, Rules.run(Rules.CUSTODY_DAYS, Rules.RELEASED_DAYS).get("passed"));
    }

    @Test
    void aSettingThatBreaksADeadlineFailsTheTestPlan() {
        assertEquals(2, Rules.run(Rules.CUSTODY_DAYS, 60).get("passed"));
    }

    @Test
    void noticeWaitsForTheCrosswalk() throws Exception {
        try (var before = new Conversion(Set.of()); var after = new Conversion(ALL)) {
            assertEquals(false, Notices.build(before, "M26-0017").get("issued"));
            var notice = Notices.build(after, "M26-0017");
            assertEquals(true, notice.get("issued"));
            var text = notice.get("text").toString();
            assertTrue(text.contains("Speeding (TR 46.61.400)"), text);
            assertFalse(text.contains("$case"), text);
        }
    }

    @Test
    void noticeIsRefusedForHeldOrUnaddressedCases() throws Exception {
        try (var c = new Conversion(ALL)) {
            assertEquals(false, Notices.build(c, "M26-0051").get("issued"));
            assertEquals(false, Notices.build(c, "M26-0037").get("issued"));
        }
    }

    @Test
    void serverAnswersAndRejectsAbsurdSettings() throws Exception {
        var server = Web.start(0);
        try (var client = HttpClient.newHttpClient()) {
            var base = "http://localhost:" + server.getAddress().getPort();
            assertEquals(200, get(client, base + "/health"));
            assertEquals(400, get(client, base + "/api/rules?releasedDays=99999"));
        } finally {
            server.stop(0);
        }
    }

    private static int get(HttpClient client, String url) throws Exception {
        return client.send(HttpRequest.newBuilder(URI.create(url)).build(), HttpResponse.BodyHandlers.discarding()).statusCode();
    }
}
