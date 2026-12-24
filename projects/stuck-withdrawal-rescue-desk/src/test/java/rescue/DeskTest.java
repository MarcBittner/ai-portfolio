package rescue;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.Callable;
import java.util.concurrent.Executors;
import java.util.stream.StreamSupport;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.dao.DuplicateKeyException;
import org.springframework.jdbc.core.simple.JdbcClient;

/** Runs against a real Ethereum node and a real PostgreSQL, through the HTTP API. */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class DeskTest {
    static final String PAYEE = "0x00000000000000000000000000000000000c0ffe";
    static final HttpClient HTTP = HttpClient.newHttpClient();
    static final ObjectMapper JSON = new ObjectMapper();

    @LocalServerPort int port;
    @Autowired JdbcClient db;
    @Autowired Node node;
    @Autowired Events events;
    @Autowired Signer signer;
    @Autowired Desk service;

    record Reply(int status, JsonNode body) {}

    JsonNode desk;

    @BeforeEach
    void reset() throws Exception { desk = post("/api/reset", "{}").body(); }

    Reply send(String method, String path, String body, String... headers) throws Exception {
        var request = HttpRequest.newBuilder(URI.create("http://127.0.0.1:" + port + path))
                .header("Content-Type", "application/json")
                .method(method, body == null ? HttpRequest.BodyPublishers.noBody() : HttpRequest.BodyPublishers.ofString(body));
        if (headers.length > 0) request.headers(headers);
        var answer = HTTP.send(request.build(), HttpResponse.BodyHandlers.ofString());
        var reply = new Reply(answer.statusCode(), JSON.readTree(answer.body()));
        if (reply.body().has("version")) desk = reply.body();
        return reply;
    }

    Reply post(String path, String body, String... headers) throws Exception { return send("POST", path, body, headers); }

    Reply act(String path) throws Exception { return post(path, "{\"version\":" + desk.get("version") + "}"); }

    Reply move(String id, String move) throws Exception { return act("/api/withdrawals/" + id + "/" + move); }

    void mine(int blocks) throws Exception {
        assertThat(post("/api/chain/blocks", "{\"blocks\":" + blocks + ",\"version\":" + desk.get("version") + "}").status()).isEqualTo(200);
    }

    Reply settings(String base, String ceiling, String confirmations) throws Exception {
        return send("PUT", "/api/settings", "{\"baseFeeGwei\":" + base + ",\"ceilingGwei\":" + ceiling
                + ",\"confirmations\":" + confirmations + ",\"version\":" + desk.get("version") + "}");
    }

    Reply create(String amount, String fault, String key) throws Exception {
        return post("/api/withdrawals", "{\"payee\":\"" + PAYEE + "\",\"amount\":\"" + amount + "\",\"fault\":\"" + fault + "\"}",
                "Idempotency-Key", key);
    }

    JsonNode w(String id) {
        return StreamSupport.stream(desk.get("withdrawals").spliterator(), false).filter(x -> x.get("id").asText().equals(id)).findFirst().orElseThrow();
    }

    String state(String id) { return w(id).get("state").asText(); }

    int books(String field) { return desk.get("books").get(field).asInt(); }

    @Test
    void theSampleOpensWithOneStuckNonceAndFourWithdrawalsBehindIt() {
        assertThat(state("W-2004")).isEqualTo("Stuck: offers 12 gwei, costs 30 gwei");
        assertThat(state("W-2007")).isEqualTo("Signed, not in our node");
        assertThat(state("W-2005")).isEqualTo("Waits for nonce 3");
        var head = desk.get("headline");
        assertThat(head.get("blocker").asText()).isEqualTo("W-2004");
        assertThat(head.get("waiting")).hasSize(4);
        // 7,500 + 26,400 + 3,100.25 + 15,300
        assertThat(head.get("waitingAmount").asText()).isEqualTo("52,300.25 DUSD");
        // Three payments are final: 4,200 + 950.50 + 12,000
        assertThat(books("onChain")).isEqualTo(3);
        assertThat(books("ledger")).isEqualTo(3);
        assertThat(desk.get("books").get("ledgerAmount").asText()).isEqualTo("17,150.50 DUSD");
    }

    @Test
    void sendingAgainIsRefusedAndTheRehearsalShowsTwoPaymentsWithoutTouchingTheQueue() throws Exception {
        var refused = move("W-2004", "send-again");
        assertThat(refused.status()).isEqualTo(409);
        assertThat(refused.body().get("code").asText()).isEqualTo("unsafe");
        var before = desk;
        var shown = post("/api/withdrawals/W-2004/rehearsal", "{}").body();
        assertThat(shown.get("payments").asInt()).isEqualTo(2);
        assertThat(shown.get("paidOut").asText()).isEqualTo("36,000.00 DUSD");
        assertThat(shown.get("steps").get(1).asText()).contains("received 0 payments");
        var after = send("GET", "/api/desk", null).body();
        for (String same : List.of("version", "chain", "books", "headline")) assertThat(after.get(same)).isEqualTo(before.get(same));
        assertThat(state("W-2005")).isEqualTo("Waits for nonce 3");
    }

    @Test
    void theWholeRescuePaysEveryoneOnceEvenThroughAReplacedBlock() throws Exception {
        assertThat(move("W-2004", "speed-up").status()).isEqualTo(200);
        var signatures = w("W-2004").get("signatures");
        assertThat(signatures).hasSize(2);
        assertThat(signatures.get(0).get("nonce")).isEqualTo(signatures.get(1).get("nonce"));
        assertThat(signatures.get(1).get("maxFee").asText()).isEqualTo("62 gwei");
        mine(1);
        assertThat(state("W-2004")).isEqualTo("In a block, 1 of 3");
        assertThat(state("W-2006")).isEqualTo("In a block, 1 of 3");
        assertThat(state("W-2008")).isEqualTo("Waits for nonce 6");

        String hash = w("W-2007").get("signatures").get(0).get("hash").asText();
        assertThat(move("W-2007", "rebroadcast").status()).isEqualTo(200);
        assertThat(w("W-2007").get("signatures")).hasSize(1);
        mine(1);
        assertThat(state("W-2007")).isEqualTo("In a block, 1 of 3");

        assertThat(act("/api/chain/reorg").status()).isEqualTo(200);
        assertThat(state("W-2007")).isEqualTo("Signed, not in our node");
        assertThat(state("W-2008")).isEqualTo("Signed, not in our node");
        assertThat(state("W-2004")).isEqualTo("In a block, 2 of 3");
        assertThat(books("ledger")).isEqualTo(3);
        assertThat(move("W-2007", "send-again").status()).isEqualTo(409);

        assertThat(act("/api/rebroadcast").status()).isEqualTo(200);
        assertThat(w("W-2007").get("signatures").get(0).get("hash").asText()).isEqualTo(hash);
        mine(3);
        assertThat(books("onChain")).isEqualTo(8);
        assertThat(books("ledger")).isEqualTo(8);
        assertThat(desk.get("books").get("paidTwice")).isEmpty();
        assertThat(desk.get("headline").get("open").asInt()).isZero();
        assertThat(act("/api/rebroadcast").status()).isEqualTo(409);
    }

    @Test
    void aCancelOpensSendAgainOnlyWhenItIsFinalAndTheOldBytesAreThenWorthless() throws Exception {
        assertThat(move("W-2004", "cancel").status()).isEqualTo(200);
        mine(1);
        assertThat(state("W-2004")).isEqualTo("Cancel in a block, 1 of 3");
        assertThat(move("W-2004", "send-again").status()).isEqualTo(409);
        mine(2);
        assertThat(state("W-2004")).isEqualTo("Cancelled, final");
        assertThat(move("W-2004", "send-again").status()).isEqualTo(200);
        assertThat(w("W-2004").get("nonce").asInt()).isEqualTo(8);
        String old = w("W-2004").get("signatures").get(0).get("raw").asText();
        assertThatThrownBy(() -> node.sendRaw(old)).isInstanceOf(Node.Refused.class).hasMessageContaining("nonce too low");
        act("/api/rebroadcast");
        mine(3);
        assertThat(state("W-2004")).isEqualTo("Paid, final");
        assertThat(books("onChain")).isEqualTo(8);
        assertThat(books("ledger")).isEqualTo(8);
        assertThat(move("W-2004", "send-again").status()).isEqualTo(409);
    }

    @Test
    void twentyPressesAtOnceMakeOneNewSignature() throws Exception {
        String body = "{\"version\":" + desk.get("version") + "}";
        List<Integer> answers = together(20, () -> HTTP.send(HttpRequest.newBuilder(
                URI.create("http://127.0.0.1:" + port + "/api/withdrawals/W-2004/speed-up")).header("Content-Type", "application/json")
                .POST(HttpRequest.BodyPublishers.ofString(body)).build(), HttpResponse.BodyHandlers.discarding()).statusCode());
        assertThat(answers).filteredOn(s -> s == 200).hasSize(1);
        assertThat(answers).filteredOn(s -> s == 409).hasSize(19);
        send("GET", "/api/desk", null);
        assertThat(w("W-2004").get("signatures")).hasSize(2);
    }

    @Test
    void theSameRequestSentTenTimesAtOnceIsOneWithdrawal() throws Exception {
        String key = UUID.randomUUID().toString();
        String body = "{\"payee\":\"" + PAYEE + "\",\"amount\":\"250.75\"}";
        List<Integer> answers = together(10, () -> HTTP.send(HttpRequest.newBuilder(
                URI.create("http://127.0.0.1:" + port + "/api/withdrawals")).headers("Content-Type", "application/json", "Idempotency-Key", key)
                .POST(HttpRequest.BodyPublishers.ofString(body)).build(), HttpResponse.BodyHandlers.discarding()).statusCode());
        assertThat(answers).containsOnly(201);
        send("GET", "/api/desk", null);
        assertThat(desk.get("withdrawals")).hasSize(9);
        assertThat(create("9", "NONE", key).status()).isEqualTo(409);
    }

    <T> List<T> together(int n, Callable<T> work) throws Exception {
        try (var pool = Executors.newFixedThreadPool(n)) {
            var out = new ArrayList<T>();
            for (var f : pool.invokeAll(java.util.Collections.nCopies(n, work))) out.add(f.get());
            return out;
        }
    }

    @Test
    void theDatabaseItselfRefusesASecondNonceThatCouldPay() {
        assertThatThrownBy(() -> db.sql("INSERT INTO nonce_slot VALUES (99, 'W-2004', 'OPEN')").update()).isInstanceOf(DuplicateKeyException.class);
        assertThatThrownBy(() -> db.sql("INSERT INTO nonce_slot VALUES (99, 'W-2001', 'OPEN')").update()).isInstanceOf(DuplicateKeyException.class);
    }

    @Test
    void theSignerRefusesANonceThatIsNotOpenAndAFeeAboveTheCeiling() {
        var fees = new Rules.Fees(62 * Rules.GWEI, 2 * Rules.GWEI);
        assertThatThrownBy(() -> signer.sign(0, Rules.Kind.PAY, fees)).hasMessageContaining("not open");
        assertThatThrownBy(() -> signer.sign(42, Rules.Kind.PAY, fees)).hasMessageContaining("not open");
        assertThatThrownBy(() -> signer.sign(3, Rules.Kind.PAY, new Rules.Fees(101 * Rules.GWEI, 2 * Rules.GWEI))).hasMessageContaining("ceiling");
    }

    @Test
    void aLostAnswerAndAStoppedWorkerBothRecoverWithoutASecondSignature() throws Exception {
        assertThat(create("10", "ANSWER_LOST", UUID.randomUUID().toString()).status()).isEqualTo(201);
        assertThat(w("W-2009").get("signatures").get(0).get("sent").asText()).isEqualTo("Sent, answer lost");
        assertThat(w("W-2009").get("signatures").get(0).get("seen").asText()).isEqualTo("In the pool");
        assertThat(create("11", "WORKER_STOPS", UUID.randomUUID().toString()).status()).isEqualTo(201);
        assertThat(state("W-2010")).isEqualTo("Signed, not in our node");
        move("W-2004", "speed-up");
        act("/api/rebroadcast");
        mine(3);
        assertThat(books("onChain")).isEqualTo(10);
        assertThat(books("ledger")).isEqualTo(10);
    }

    @Test
    void anEventDeliveredTwiceIsBookedOnce() throws Exception {
        db.sql("UPDATE outbox SET published = false").update();
        events.drain();
        send("GET", "/api/desk", null);
        assertThat(books("ledger")).isEqualTo(3);
        events.post(new Events.Event("older-run:1", "older-run", "W-2004", "paid", "", 5));
        send("GET", "/api/desk", null);
        assertThat(books("ledger")).isEqualTo(3);
    }

    @Test
    void aPaymentThatFailsOnChainUsesItsNonceAndIsNotBooked() throws Exception {
        create("10", "NONE", UUID.randomUUID().toString());
        node.blockPayee(desk.get("wallet").get("token").asText(), PAYEE);
        move("W-2004", "speed-up");
        act("/api/rebroadcast");
        mine(3);
        assertThat(state("W-2009")).isEqualTo("Failed on chain, not paid");
        assertThat(books("ledger")).isEqualTo(8);
        assertThat(create("10", "NONE", UUID.randomUUID().toString()).body().get("detail").asText()).contains("payee is blocked");
    }

    @Test
    void theCeilingAndTheBaseFeeChangeTheAdvice() throws Exception {
        assertThat(settings("30", "35", "3").status()).isEqualTo(200);
        assertThat(move("W-2004", "speed-up").body().get("detail").asText()).contains("35.75 gwei");
        assertThat(settings("10", "35", "3").status()).isEqualTo(200);
        assertThat(desk.get("headline").get("steps").get(0).get("move").asText()).isEqualTo("REBROADCAST");
        assertThat(settings("10", "35", "1").status()).isEqualTo(422);
        assertThat(settings("0", "35", "3").status()).isEqualTo(422);
        assertThat(settings("null", "35", "3").status()).isEqualTo(422);
        assertThat(settings("\"abc\"", "35", "3").status()).isEqualTo(422);
    }

    @Test
    void wrongInputIsRefusedWithAReason() throws Exception {
        for (String amount : List.of("", "abc", "-5", "0", "1e99999999", "0.0000001", "100001")) {
            assertThat(create(amount, "NONE", UUID.randomUUID().toString()).status()).as(amount).isEqualTo(422);
        }
        assertThat(create("5", "NO_SUCH", UUID.randomUUID().toString()).status()).isEqualTo(422);
        assertThat(create("5", "NONE", "short").status()).isEqualTo(422);
        // One letter of the checksummed address has the wrong case.
        assertThat(post("/api/withdrawals", "{\"payee\":\"0x00000000000000000000000000000000000c0ffE\",\"amount\":\"5\"}",
                "Idempotency-Key", UUID.randomUUID().toString()).body().get("detail").asText()).contains("checksum");
        assertThat(move("W-9999", "cancel").status()).isEqualTo(404);
        assertThat(move("W-2004", "no-such-move").status()).isEqualTo(404);
        assertThat(post("/api/withdrawals/W-2004/cancel", "{}").status()).isEqualTo(422);
        assertThat(post("/api/withdrawals/W-2004/cancel", "not json").status()).isEqualTo(422);
    }

    @Test
    void whenTheNodeDiesTheDeskSaysSoAndResetBringsItBack() throws Exception {
        node.stop();
        assertThat(send("GET", "/api/desk", null).status()).isEqualTo(424);
        assertThat(move("W-2004", "speed-up").status()).isEqualTo(424);
        assertThat(send("GET", "/health", null).status()).isEqualTo(200);
        assertThat(post("/api/reset", "{}").status()).isEqualTo(200);
        assertThat(w("W-2004").get("signatures")).hasSize(1);
    }

    @Test
    void theApiDescriptionNamesEveryRoute() throws Exception {
        String yaml = HTTP.send(HttpRequest.newBuilder(URI.create("http://127.0.0.1:" + port + "/openapi.yaml")).build(),
                HttpResponse.BodyHandlers.ofString()).body();
        for (String route : List.of("/health", "/api/desk", "/api/withdrawals", "/api/withdrawals/{id}/{move}", "/api/withdrawals/{id}/rehearsal",
                "/api/rebroadcast", "/api/chain/blocks", "/api/chain/reorg", "/api/settings", "/api/check", "/api/reset")) {
            assertThat(yaml).contains("\n  " + route + ":");
        }
    }

    @Test
    void aPageFromBeforeAResetCannotPressAnything() throws Exception {
        mine(1);
        String old = "{\"version\":" + desk.get("version") + "}";
        post("/api/reset", "{}");
        mine(1);
        var late = post("/api/withdrawals/W-2004/cancel", old);
        assertThat(late.status()).isEqualTo(409);
        assertThat(late.body().get("code").asText()).isEqualTo("stale");
    }

    @Test
    void aDeskNobodyHasUsedForAWhileOpensWithTheSample() throws Exception {
        mine(1);
        long before = desk.get("chain").get("block").asLong();
        assertThat(send("GET", "/api/desk", null).body().get("chain").get("block").asLong()).isEqualTo(before);
        service.lastUsed(java.time.Instant.now().minus(Desk.IDLE).minusSeconds(1));
        send("GET", "/api/desk", null);
        assertThat(desk.get("chain").get("block").asLong()).isEqualTo(before - 1);
    }

    @Test
    void aFractionOrAnEndlessRequestIsRefused() throws Exception {
        String rest = ",\"baseFeeGwei\":30,\"ceilingGwei\":100,\"confirmations\":3}";
        assertThat(post("/api/check", "{\"text\":\"A-1, 5, pay, 90, 2, pool\",\"nextNonce\":5" + rest).status()).isEqualTo(200);
        assertThat(post("/api/check", "{\"text\":\"A-1, 5, pay, 90, 2, pool\",\"nextNonce\":5.7" + rest).status()).isEqualTo(422);
        assertThat(post("/api/check", "{\"text\":\"" + "a".repeat(1_000_000) + "\"}").status()).isEqualTo(422);
    }

    @Test
    void theApiDescriptionOpensInTheBrowserAndIsNotStored() throws Exception {
        var answer = HTTP.send(HttpRequest.newBuilder(URI.create("http://127.0.0.1:" + port + "/openapi.yaml")).build(),
                HttpResponse.BodyHandlers.ofString());
        assertThat(answer.headers().firstValue("Content-Type").orElseThrow()).startsWith("text/plain");
        assertThat(answer.headers().firstValue("Cache-Control").orElseThrow()).contains("private").contains("no-store");
    }
}
