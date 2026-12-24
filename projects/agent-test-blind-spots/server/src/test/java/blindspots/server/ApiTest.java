package blindspots.server;

import static org.assertj.core.api.Assertions.assertThat;

import com.fasterxml.jackson.databind.JsonNode;
import java.util.List;
import java.util.Map;
import java.util.concurrent.CompletableFuture;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.ResponseEntity;

/** Walks the guided path against the real server and the real worker process. */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class ApiTest {
    @Autowired
    private TestRestTemplate http;

    private ResponseEntity<JsonNode> post(String path, Object body) {
        return http.postForEntity(path, body, JsonNode.class);
    }

    private JsonNode check(String before, String after, String tests) {
        ResponseEntity<JsonNode> r = post("/api/check", Map.of("before", before, "after", after, "tests", tests));
        assertThat(r.getStatusCode().value()).as(String.valueOf(r.getBody())).isEqualTo(200);
        return r.getBody();
    }

    private static JsonNode missed(JsonNode report, String replacement) {
        for (JsonNode v : report.get("versions")) {
            if (v.get("replacement").asText().equals(replacement)) {
                assertThat(v.get("result").asText()).isEqualTo("missed");
                return v;
            }
        }
        throw new AssertionError(replacement);
    }

    @Test
    void theFifthCallIsFoundPinnedAndFixed() {
        JsonNode sample = http.getForObject("/api/samples", JsonNode.class).get(0);
        String before = sample.get("before").asText();
        String after = sample.get("after").asText();
        JsonNode first = check(before, after, sample.get("tests").asText());
        assertThat(first.get("verdict").asText()).isEqualTo("gaps");
        JsonNode version = missed(first, "callsMade >= MAX_CALLS");
        JsonNode gap = version.get("gap");

        String tests = post("/api/tests", Map.of("tests", sample.get("tests").asText(), "method", gap.get("method").asText(),
            "call", gap.get("call").asText(), "kind", gap.get("other").get("kind").asText(),
            "expected", gap.get("other").get("java").asText(), "imports", List.of())).getBody().get("tests").asText();
        assertThat(check(before, after, tests).get("verdict").asText()).isEqualTo("red");

        String fixed = after.substring(0, version.get("start").asInt()) + version.get("replacement").asText()
            + after.substring(version.get("end").asInt());
        JsonNode last = check(before, fixed, tests);
        assertThat(last.get("versions").findValuesAsText("result").stream().filter("missed"::equals).count()).isEqualTo(6);
    }

    @Test
    void codeThatEatsMemoryStopsTheWorkerButNotTheServer() {
        String after = "class A { int x() { java.util.List<long[]> l = new java.util.ArrayList<>(); while (true) { l.add(new long[1_000_000]); } } }";
        String tests = "import org.junit.jupiter.api.Test; class T { @Test void t() { new A().x(); } }";
        ResponseEntity<JsonNode> r = post("/api/check", Map.of("before", "", "after", after, "tests", tests));
        assertThat(r.getStatusCode().value()).isEqualTo(422);
        assertThat(r.getBody().get("error").asText()).contains("memory");
        assertThat(http.getForEntity("/health", String.class).getStatusCode().value()).isEqualTo(200);
    }

    @Test
    void wrongInputIsAnsweredInWords() {
        assertThat(post("/api/check", Map.of("after", "class A {}")).getStatusCode().value()).isEqualTo(422);
        ResponseEntity<JsonNode> big = post("/api/check", Map.of("before", "", "after", "x".repeat(30_000), "tests", ""));
        assertThat(big.getStatusCode().value()).isEqualTo(422);
        assertThat(big.getBody().get("error").asText()).contains("20,000");
        assertThat(post("/api/ticket", Map.of("ticket", "")).getStatusCode().value()).isEqualTo(422);
    }

    @Test
    void aMalformedImportIsAnsweredInWords() {
        for (Object imports : List.of(List.of("x"), java.util.Collections.singletonList(null), List.of("java.util.List;\nclass X {}"))) {
            ResponseEntity<JsonNode> r = post("/api/tests", Map.of("tests", "class T {}", "method", "x", "call", "A.x(2)",
                "kind", "returns", "expected", "1", "imports", imports));
            assertThat(r.getStatusCode().value()).isEqualTo(422);
        }
    }

    @Test
    void aCrowdIsSentAwayAtOnceAndThePageStillAnswers() throws Exception {
        String code = "class A {" + "static int x(int a) { return a > 2 && a < 90 ? a * 7 : a - 1; }\n"
            + java.util.stream.IntStream.range(0, 12).mapToObj(i -> "static int f" + i + "(int a, int b) { return a > " + i
                + " && b < 9 ? a * 3 + b : a - b; }").collect(java.util.stream.Collectors.joining("\n")) + "}";
        String test = "import static org.junit.jupiter.api.Assertions.*; import org.junit.jupiter.api.Test; class T { @Test void t() { assertEquals(21, A.x(3)); } }";
        List<CompletableFuture<Integer>> crowd = new java.util.ArrayList<>();
        java.util.concurrent.ExecutorService visitors = java.util.concurrent.Executors.newFixedThreadPool(30);
        for (int i = 0; i < 30; i++) {
            Map<String, String> body = Map.of("before", "", "after", code + " ".repeat(i), "tests", test);
            crowd.add(CompletableFuture.supplyAsync(() -> post("/api/check", body).getStatusCode().value(), visitors));
        }
        Thread.sleep(1500);
        long asked = System.nanoTime();
        assertThat(http.getForEntity("/health", String.class).getStatusCode().value()).isEqualTo(200);
        assertThat(java.time.Duration.ofNanos(System.nanoTime() - asked)).isLessThan(java.time.Duration.ofSeconds(1));
        assertThat(crowd.stream().filter(f -> f.isDone() && f.join() == 409).count()).as("sent away at once").isGreaterThan(15);
        assertThat(crowd.stream().map(CompletableFuture::join)).containsOnly(200, 409);
        visitors.shutdown();
    }

    @Test
    void twoVisitorsAtOnceEachGetTheirOwnAnswer() {
        String test = "import static org.junit.jupiter.api.Assertions.*; import org.junit.jupiter.api.Test; class T { @Test void t() { assertEquals(3, A.x(3)); } }";
        var one = CompletableFuture.supplyAsync(() -> check("", "class A { static int x(int a) { return a > 2 ? a : 0; } }", test));
        var two = CompletableFuture.supplyAsync(() -> check("", "class A { static int x(int b) { return b + 1; } }", test));
        assertThat(one.join().get("verdict").asText()).isEqualTo("gaps");
        assertThat(two.join().get("verdict").asText()).isEqualTo("red");
    }
}
