package bench;

import static org.assertj.core.api.Assertions.assertThat;

import bench.Bench.Draft;
import com.fasterxml.jackson.databind.JsonNode;
import java.util.List;
import java.util.Map;
import java.util.concurrent.CompletableFuture;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.SpringBootTest.WebEnvironment;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;

@SpringBootTest(webEnvironment = WebEnvironment.RANDOM_PORT)
class ApiTest {
    @Autowired
    TestRestTemplate http;

    private org.springframework.http.ResponseEntity<JsonNode> post(String path, Object body) {
        HttpHeaders h = new HttpHeaders();
        h.setContentType(MediaType.APPLICATION_JSON);
        return http.postForEntity(path, new HttpEntity<>(body, h), JsonNode.class);
    }

    @Test
    void healthLooksAtTheDatabase() {
        assertThat(http.getForEntity("/health", String.class).getStatusCode().value()).isEqualTo(200);
    }

    @Test
    void theSamplesCanBeSentBackAsTheyAre() {
        JsonNode s = http.getForEntity("/api/samples", JsonNode.class).getBody();
        assertThat(s.get("answers")).hasSize(4);
        var r = post("/api/check", Map.of("code", s.get("answers").get(2).asText(), "schema", s.get("schema").asText(),
                "events", s.get("events").asText(), "key", s.get("key").asText()));
        assertThat(r.getStatusCode().value()).isEqualTo(200);
        assertThat(r.getBody().get("headline").asText()).startsWith("Never sent: wallet-credits");
    }

    @Test
    void aRepairComesBackWithItsReport() {
        JsonNode a = post("/api/repair", BenchTest.answer(3)).getBody();
        assertThat(a.get("by").asText()).isEqualTo("rules");
        assertThat(a.get("report").get("ok").asBoolean()).isTrue();
    }

    @Test
    void wrongInputGetsASentence() {
        Draft d = BenchTest.answer(1);
        assertThat(post("/api/check", new Draft("", d.schema(), d.events(), d.key())).getStatusCode().value()).isEqualTo(422);
        for (String body : List.of("", "[]", "null", "{\"code\":1}", "{}", "\u0000")) {
            var r = post("/api/check", body);
            assertThat(r.getStatusCode().value()).as(body).isEqualTo(422);
            assertThat(r.getBody().get("error").asText()).isNotBlank();
        }
        assertThat(post("/api/check", "x".repeat(70_000)).getStatusCode().value()).isEqualTo(413);
        assertThat(http.getForEntity("/nothing", JsonNode.class).getStatusCode().value()).isEqualTo(404);
        assertThat(http.getForEntity("/api/check", JsonNode.class).getStatusCode().value()).isEqualTo(405);
    }

    @Test
    void twoVisitorsAtOnceGetTheirOwnResult() {
        var one = CompletableFuture.supplyAsync(() -> post("/api/check", BenchTest.answer(1)).getBody());
        var four = CompletableFuture.supplyAsync(() -> post("/api/check", BenchTest.answer(4)).getBody());
        assertThat(one.join().get("ok").asBoolean()).isFalse();
        assertThat(four.join().get("ok").asBoolean()).isTrue();
    }
}
