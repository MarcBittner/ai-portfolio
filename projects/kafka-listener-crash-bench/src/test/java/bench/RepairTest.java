package bench;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import bench.Bench.Draft;
import bench.Repair.Answer;
import com.sun.net.httpserver.HttpServer;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

class RepairTest {
    private HttpServer server;
    private final AtomicReference<String> asked = new AtomicReference<>("");

    @BeforeAll
    static void role() throws Exception {
        Db.prepare();
    }

    @AfterEach
    void stop() {
        if (server != null) {
            server.stop(0);
        }
    }

    private static Repair rules() {
        return new Repair("", "", "");
    }

    private Repair model(int status, String body) throws Exception {
        server = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
        server.createContext("/v1/chat/completions", x -> {
            asked.set(new String(x.getRequestBody().readAllBytes(), StandardCharsets.UTF_8));
            byte[] b = body.getBytes(StandardCharsets.UTF_8);
            x.sendResponseHeaders(status, b.length);
            x.getResponseBody().write(b);
            x.close();
        });
        server.start();
        return new Repair("http://127.0.0.1:" + server.getAddress().getPort(), "", "");
    }

    private static String says(String text) throws Exception {
        return new com.fasterxml.jackson.databind.ObjectMapper().writeValueAsString(
                java.util.Map.of("choices", List.of(java.util.Map.of("message", java.util.Map.of("content", text)))));
    }

    @ParameterizedTest
    @ValueSource(ints = {1, 2, 3})
    void theRulesRepairEachSampleAnswerSoThatEachStoryEndsRight(int n) {
        Draft d = BenchTest.answer(n);
        Answer a = rules().repair(d);
        assertThat(a.by()).isEqualTo("rules");
        assertThat(a.report().ok()).as(a.draft().code() + a.report().headline()).isTrue();
        assertThat(a.changes()).isNotEmpty();
        // The plain run still does the same work as before.
        assertThat(a.report().sent()).isEqualTo(BenchTest.check(d).sent());
    }

    @Test
    void theThirdAnswerNeedsOneChange() {
        Answer a = rules().repair(BenchTest.answer(3));
        assertThat(a.changes()).hasSize(1);
        assertThat(a.draft().code()).isEqualTo(BenchTest.answer(3).code().replace("@Transactional\n", "@Transactional(rollbackFor = Exception.class)\n"));
    }

    @Test
    void theSecondAnswerKeepsItsCheckBecauseTheKeyDecidesInsideATransaction() {
        Answer a = rules().repair(BenchTest.answer(2));
        assertThat(a.changes()).hasSize(2);
        assertThat(a.draft().code()).contains("SELECT COUNT").contains("@Transactional").contains(".join()").doesNotContain("ON CONFLICT");
    }

    @Test
    void anInsertWithoutALookBecomesTheFirstStep() {
        String code = rules().repair(BenchTest.body("", """
                jdbc.update("UPDATE accounts SET balance_cents = balance_cents + ? WHERE id = ?", e.amountCents(), e.accountId());
                jdbc.update("INSERT INTO processed_event (event_id) VALUES (?)", e.paymentId());""")).draft().code();
        assertThat(code.split("INSERT INTO processed_event", -1)).hasSize(2);
        assertThat(code.indexOf("ON CONFLICT")).isLessThan(code.indexOf("UPDATE accounts"));
    }

    @Test
    void aMissingMarkerTableIsAdded() {
        Draft d = BenchTest.answer(1);
        String only = "CREATE TABLE accounts (id VARCHAR(20) PRIMARY KEY, balance_cents BIGINT NOT NULL);\nINSERT INTO accounts VALUES ('acc-1', 1000);";
        Answer a = rules().repair(new Draft(d.code(), only, d.events(), d.key()));
        assertThat(a.draft().schema()).startsWith(only).contains("CREATE TABLE processed_event");
        assertThat(a.report().ok()).as(a.report().headline()).isTrue();
    }

    @Test
    void aSwallowedErrorIsPassedOn() {
        Draft d = BenchTest.body("", """
                try {
                    if (jdbc.update("INSERT INTO processed_event VALUES (?) ON CONFLICT DO NOTHING", e.paymentId()) == 0) { return; }
                    jdbc.update("UPDATE accounts SET balance_cents = balance_cents + ? WHERE id = ?", e.amountCents(), e.accountId());
                    kafka.send("out", e.paymentId(), "done").get();
                } catch (Exception x) {
                    log.error("failed", x);
                }""");
        Answer a = rules().repair(d);
        assertThat(a.report().ok()).as(a.draft().code() + a.report().headline()).isTrue();
        assertThat(a.draft().code()).contains("throw x;");
    }

    @Test
    void whatTheRulesCannotRepairIsSaid() {
        Answer a = rules().repair(BenchTest.body("", "kafka.send(\"out\", e.paymentId(), UUID.randomUUID().toString()).join();"));
        assertThat(a.report().ok()).isFalse();
        assertThat(a.label()).contains("still");
    }

    @Test
    void aListenerThatIsRightOrPlainlyBrokenIsNotRepaired() {
        assertThatThrownBy(() -> rules().repair(BenchTest.answer(4))).isInstanceOf(BadInput.class).hasMessageContaining("nothing to repair");
        assertThatThrownBy(() -> rules().repair(BenchTest.body("", "throw new IllegalStateException(\"no\");")))
                .isInstanceOf(BadInput.class).hasMessageContaining("plain delivery");
    }

    @Test
    void aGoodModelAnswerIsShownAsTheModelsAfterItPassed() throws Exception {
        String good = BenchTest.answer(3).code().replace(".get()", ".join()");
        Answer a = model(200, says("Here:\n```java\n" + good + "```\nDone.")).repair(BenchTest.answer(2));
        assertThat(a.by()).isEqualTo("model");
        assertThat(a.draft().code()).isEqualTo(good);
        assertThat(a.report().ok()).isTrue();
        assertThat(asked.get()).contains("PaymentListener").contains("The consumer dies").contains("processed_event");
    }

    @Test
    void aModelAnswerThatFailsAStoryIsRefusedWithTheReason() throws Exception {
        Answer a = model(200, says("```java\n" + BenchTest.answer(2).code() + "```")).repair(BenchTest.answer(1));
        assertThat(a.by()).isEqualTo("rules");
        assertThat(a.label()).contains("model").contains("accounts acc-1");
        assertThat(a.report().ok()).isTrue();
    }

    @Test
    void aModelAnswerThatDoesLessWorkIsRefused() throws Exception {
        String idle = "class L { JdbcTemplate jdbc; @KafkaListener void on(E e) { } }";
        Answer a = model(200, says("```java\n" + idle + "\n```")).repair(BenchTest.answer(1));
        assertThat(a.by()).isEqualTo("rules");
        assertThat(a.label()).contains("does not do the same work");
    }

    @ParameterizedTest
    @ValueSource(strings = {"", "{}", "not json", "{\"choices\":[]}", "{\"choices\":[{\"message\":{\"content\":\"no code\"}}]}",
        "{\"choices\":[{\"message\":{\"content\":\"```java\\nclass {\\n```\"}}]}", "{\"choices\":[{\"message\":{\"content\":null}}]}"})
    void nonsenseFromTheModelEndsInTheRules(String body) throws Exception {
        Answer a = model(200, body).repair(BenchTest.answer(1));
        assertThat(a.by()).isEqualTo("rules");
        assertThat(a.report().ok()).isTrue();
    }

    @Test
    void aModelThatIsAwayEndsInTheRules() throws Exception {
        assertThat(model(500, "x").repair(BenchTest.answer(1)).label()).contains("500");
        Answer a = new Repair("http://127.0.0.1:1", "", "").repair(BenchTest.answer(1));
        assertThat(a.by()).isEqualTo("rules");
        assertThat(a.label()).contains("did not answer");
    }

    @Test
    void anOfflineGatewayAnswerIsNotCalledAModel() throws Exception {
        Answer a = model(200, "{\"x_tier\":\"offline\"," + says("```java\n" + BenchTest.answer(4).code() + "```").substring(1)).repair(BenchTest.answer(1));
        assertThat(a.by()).isEqualTo("rules");
    }

    @Test
    void aSlowModelDoesNotKeepOtherVisitorsWaiting() throws Exception {
        var inModel = new java.util.concurrent.CountDownLatch(1);
        var letGo = new java.util.concurrent.CountDownLatch(1);
        server = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
        server.createContext("/v1/chat/completions", x -> {
            inModel.countDown();
            try {
                letGo.await(20, java.util.concurrent.TimeUnit.SECONDS);
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
            x.sendResponseHeaders(500, -1);
            x.close();
        });
        server.start();
        Api api = new Api(new com.fasterxml.jackson.databind.ObjectMapper(), new Repair("http://127.0.0.1:" + server.getAddress().getPort(), "", ""));
        var slow = java.util.concurrent.CompletableFuture.supplyAsync(() -> api.answer(BenchTest.answer(3), true));
        assertThat(inModel.await(20, java.util.concurrent.TimeUnit.SECONDS)).isTrue();
        var other = java.util.concurrent.CompletableFuture.supplyAsync(() -> api.answer(BenchTest.answer(4), false));
        assertThat(other.get(15, java.util.concurrent.TimeUnit.SECONDS)).isInstanceOf(Bench.Report.class);
        assertThat(slow.isDone()).isFalse();
        letGo.countDown();
        assertThat(((Answer) slow.get()).by()).isEqualTo("rules");
    }

    @Test
    void anExistingRollbackForIsWidenedAndNotWrittenTwice() {
        Draft d = BenchTest.answer(3);
        Answer a = rules().repair(new Draft(d.code().replace("@Transactional\n", "@Transactional(rollbackFor = IOException.class)\n"), d.schema(), d.events(), d.key()));
        assertThat(a.report().ok()).isTrue();
        assertThat(a.draft().code()).contains("@Transactional(rollbackFor = Exception.class)\n");
    }
}
