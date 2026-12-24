package stall;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CountDownLatch;
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class ApiTest {

  @LocalServerPort private int port;
  private final HttpClient http = HttpClient.newHttpClient();

  private HttpResponse<String> post(String path, String type, String body) throws Exception {
    return http.send(HttpRequest.newBuilder(URI.create("http://localhost:" + port + path)).header("Content-Type", type)
        .POST(HttpRequest.BodyPublishers.ofString(body)).build(), HttpResponse.BodyHandlers.ofString());
  }

  private HttpResponse<String> run(String body) throws Exception {
    return post("/api/runs", "application/json", body);
  }

  @Test
  void aRunAnswersWithWhatWasMeasured() throws Exception {
    var r = run("{\"version\":\"inside\",\"requests\":4,\"checkMs\":200,\"pool\":1,\"timeoutMs\":300}");
    assertThat(r.statusCode()).isEqualTo(200);
    assertThat(r.body()).contains("\"answered\":2", "\"cause\":\"REMOTE_CALL\"", "\"needed\":5");
  }

  @Test
  void wrongInputGetsAReasonAndNeverAServerError() throws Exception {
    for (String body : new String[] {"", "{}", "[1]", "null", "{\"version\":\"inside\",\"requests\":\"many\"}",
        "{\"version\":\"inside\",\"requests\":4.5,\"checkMs\":200,\"pool\":1,\"timeoutMs\":300}",
        "{\"version\":\"inside\",\"requests\":4000,\"checkMs\":200,\"pool\":1,\"timeoutMs\":300}",
        "{\"version\":\"x\",\"requests\":4,\"checkMs\":200,\"pool\":1,\"timeoutMs\":300}"}) {
      var r = run(body);
      assertThat(r.statusCode()).as(body).isEqualTo(422);
      assertThat(r.body()).as(body).contains("\"error\"");
    }
    assertThat(post("/api/runs", "text/plain", "x").statusCode()).isEqualTo(422);
  }

  @Test
  void aPastedDumpIsRead() throws Exception {
    String dump;
    try (var in = getClass().getResourceAsStream("/dumps/remote-call-oracle.txt")) {
      dump = new String(in.readAllBytes(), StandardCharsets.UTF_8);
    }
    var r = post("/api/dumps", "text/plain", dump);
    assertThat(r.statusCode()).isEqualTo(200);
    assertThat(r.body()).contains("REMOTE_CALL", "TaxClient.rateFor");
    assertThat(post("/api/dumps", "text/plain", "").statusCode()).isEqualTo(422);
    assertThat(post("/api/dumps", "text/plain", "hello").body()).contains("not a thread dump");
    assertThat(post("/api/dumps", "text/plain", "x".repeat(Api.DUMP_LIMIT + 1)).body()).contains("larger than 2 MB");
  }

  @Test
  void anUnknownAddressLeadsBackToThePage() throws Exception {
    var r = http.send(HttpRequest.newBuilder(URI.create("http://localhost:" + port + "/nope")).header("Accept", "text/html").build(),
        HttpResponse.BodyHandlers.ofString());
    assertThat(r.statusCode()).isEqualTo(404);
    assertThat(r.body()).contains("<a href=\"/\">").doesNotContain("Whitelabel");
  }

  @Test
  void aFullGateSaysSoAndOpensAgain() throws Exception {
    Gate gate = new Gate(1, 50);
    CountDownLatch inside = new CountDownLatch(1);
    CountDownLatch leave = new CountDownLatch(1);
    var first = CompletableFuture.supplyAsync(() -> gate.pass(() -> {
      inside.countDown();
      try {
        leave.await();
      } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
      }
      return "done";
    }));
    inside.await();
    assertThatThrownBy(() -> gate.pass(() -> "second")).isInstanceOf(Gate.Full.class).hasMessageContaining("Try again");
    leave.countDown();
    assertThat(first.join()).isEqualTo("done");
    assertThat(gate.pass(() -> "third")).isEqualTo("third");
  }
}
