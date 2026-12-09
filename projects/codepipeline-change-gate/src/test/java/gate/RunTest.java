package gate;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;

/** Runs against the real HTTP server so the ServiceNow and Bitbucket clients are exercised. */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class RunTest {
    @Autowired Pipeline pipeline;
    @LocalServerPort int port;

    private final Spec prod = Spec.parse("payments-api to production with a canary");

    @Test
    void healthyRunWaitsForApprovalThenCloses() {
        Pipeline.Run r = pipeline.start(prod, "healthy");
        assertEquals("awaiting-approval", r.status);
        assertEquals(0, r.traffic.size());
        pipeline.decide(r, true);
        assertEquals("succeeded", r.status);
        assertEquals(100, r.traffic.getLast().greenPercent());
        assertEquals(5, r.calls.size());
        assertThrows(IllegalStateException.class, () -> pipeline.decide(r, true));
    }

    @Test
    void securityFindingStopsAtCheckmarxEvenWithARaisedFloor() {
        Pipeline.Run r = pipeline.start(Spec.parse("Ship payments-api to production with 85% coverage."), "security-finding");
        assertEquals("Checkmarx", r.steps.getLast().stage());
        assertEquals("failed", r.status);
    }

    @Test
    void failedGatesNeverOpenAChange() {
        for (String scenario : new String[] {"coverage-drop", "security-finding"}) {
            Pipeline.Run r = pipeline.start(prod, scenario);
            assertEquals("failed", r.status);
            assertNull(r.changeNumber);
        }
    }

    @Test
    void badCanaryRollsBackAndRejectionStops() {
        Pipeline.Run bad = pipeline.decide(pipeline.start(prod, "bad-canary"), true);
        assertEquals("failed", bad.status);
        assertEquals(0, bad.traffic.getLast().greenPercent());
        Pipeline.Run rejected = pipeline.decide(pipeline.start(prod, "healthy"), false);
        assertEquals("failed", rejected.status);
        assertEquals(0, rejected.traffic.size());
    }

    @Test
    void unsignedWebhookIsRefused() throws Exception {
        var request = HttpRequest.newBuilder(URI.create("http://127.0.0.1:" + port + "/api/webhooks/bitbucket"))
                .POST(HttpRequest.BodyPublishers.ofString("{}")).build();
        assertEquals(401, HttpClient.newHttpClient().send(request, HttpResponse.BodyHandlers.discarding()).statusCode());
    }
}
