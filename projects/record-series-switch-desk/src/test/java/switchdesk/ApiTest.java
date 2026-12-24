package switchdesk;

import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class ApiTest {
    @Autowired
    TestRestTemplate http;

    static String key(int n) {
        return "%032x".formatted(n);
    }

    ResponseEntity<String> call(HttpMethod method, String path, String key, Object body) {
        var headers = new HttpHeaders();
        headers.set("X-Workspace", key);
        headers.setContentType(MediaType.APPLICATION_JSON);
        return http.exchange(path, method, new HttpEntity<>(body, headers), String.class);
    }

    static Map<String, Object> edit(int rev, String title) {
        return Map.of("type", "EDIT", "series", "HP", "id", "HP-000010", "rev", rev, "change", Map.of("title", title));
    }

    @Test
    void aLostSampleIsBuiltAgainFromWhatTheVisitorDid() {
        String key = key(1);
        assertEquals(410, call(HttpMethod.GET, "/api/series/HP", key, null).getStatusCode().value());
        var actions = List.of(Map.of("type", "HELPFUL_RULES", "series", "HP"), edit(1, "Kept over a restart"), edit(1, "Refused then, refused now"));
        assertEquals(200, call(HttpMethod.POST, "/api/workspace", key, Map.of("actions", actions)).getStatusCode().value());
        assertTrue(call(HttpMethod.GET, "/api/series/HP/records/HP-000010", key, null).getBody().contains("Kept over a restart"));
        assertTrue(call(HttpMethod.GET, "/api/series/HP", key, null).getBody().contains("2 damaged files need a decision"));
    }

    @Test
    void visitorsDoNotSeeEachOther() {
        for (int n = 2; n <= 3; n++) call(HttpMethod.POST, "/api/workspace", key(n), Map.of("actions", List.of()));
        assertEquals(200, call(HttpMethod.POST, "/api/actions", key(2), edit(1, "Mine")).getStatusCode().value());
        assertFalse(call(HttpMethod.GET, "/api/series/HP/records/HP-000010", key(3), null).getBody().contains("Mine"));
        assertEquals(409, call(HttpMethod.POST, "/api/actions", key(2), edit(1, "Again")).getStatusCode().value());
        assertEquals(409, call(HttpMethod.POST, "/api/actions", key(2), Map.of("type", "SWITCH", "series", "HP")).getStatusCode().value());
    }

    @Test
    void wrongInputGetsAReasonAndNeverAServerError() {
        call(HttpMethod.POST, "/api/workspace", key(4), Map.of("actions", List.of()));
        assertEquals(422, call(HttpMethod.GET, "/api/series/HP", "../../x", null).getStatusCode().value());
        assertEquals(404, call(HttpMethod.GET, "/api/series/ZZ", key(4), null).getStatusCode().value());
        assertEquals(404, call(HttpMethod.GET, "/api/series/HP/records/LS-000001", key(4), null).getStatusCode().value());
        assertEquals(400, call(HttpMethod.POST, "/api/actions", key(4), Map.of("type", "DROP")).getStatusCode().value());
        assertEquals(422, call(HttpMethod.POST, "/api/actions", key(4), Map.of("series", "HP")).getStatusCode().value());
        assertEquals(404, call(HttpMethod.POST, "/api/actions", key(4), Map.of("type", "SWITCH")).getStatusCode().value());
        assertEquals(422, call(HttpMethod.POST, "/api/actions", key(4), Map.of("type", "RULES", "series", "HP", "rules",
            Map.of("text", "UTF_8", "year", "PIVOT_30", "files", "BINARY", "codes", Map.of("Q", "OPEN")))).getStatusCode().value());
        assertEquals(422, call(HttpMethod.POST, "/api/actions", key(4), edit(1, "Dvořák")).getStatusCode().value());
        assertEquals(422, call(HttpMethod.POST, "/api/compare", key(4), Map.of("oldExport", "x", "newExport", "")).getStatusCode().value());
        assertEquals(413, call(HttpMethod.POST, "/api/compare", key(4), Map.of("oldExport", "x".repeat(2_100_000))).getStatusCode().value());
    }

    @Test
    void theSampleExportsGoThroughTheSameCheck() {
        call(HttpMethod.POST, "/api/workspace", key(5), Map.of("actions", List.of()));
        String was = call(HttpMethod.GET, "/api/series/HP/export?from=old", key(5), null).getBody();
        String now = call(HttpMethod.GET, "/api/series/HP/export?from=new", key(5), null).getBody();
        String verdict = call(HttpMethod.POST, "/api/compare", key(5), Map.of("oldExport", was, "newExport", now)).getBody();
        assertTrue(verdict.contains("12 closed records would open to the public"), verdict.substring(0, 300));
    }

    @Test
    void aLongListOfDifferencesIsCutButItsCountIsNot() {
        var was = new StringBuilder("id,title,date,access,sha256\n");
        var now = new StringBuilder(was);
        for (int i = 1; i <= 300; i++) {
            was.append(i).append(",Log,1931,closed,").append("a".repeat(64)).append('\n');
            now.append(i).append(",Log,1931,open,").append("a".repeat(64)).append('\n');
        }
        var body = call(HttpMethod.POST, "/api/compare", key(6), Map.of("oldExport", was.toString(), "newExport", now.toString())).getBody();
        assertTrue(body.contains("\"total\":300"), body.substring(0, 300));
    }

    @Test
    void aWrongAddressGetsAPageThatLeadsBack() {
        var headers = new HttpHeaders();
        headers.setAccept(List.of(MediaType.TEXT_HTML));
        var answer = http.exchange("/nope", HttpMethod.GET, new HttpEntity<>(headers), String.class);
        assertEquals(404, answer.getStatusCode().value());
        assertTrue(answer.getBody().contains("href=\"/\""), answer.getBody());
    }
}
