package burst;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.Map;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.reactive.server.WebTestClient;

/** Needs a Redis at REDIS_URL. */
@SpringBootTest
@AutoConfigureWebTestClient(timeout = "60000")
class WritePathTest {
    @Autowired BurstRun runs;
    @Autowired WebTestClient web;

    private BurstRun.Result run(boolean dedupe, boolean merge) {
        return runs.run(new BurstRun.Settings(600, 30, 20, 25, dedupe, merge, 7L)).block();
    }

    private void send(String key, long cents, int status) {
        web.post().uri("/api/orders").header("Idempotency-Key", key)
                .bodyValue(Map.of("orderId", "ord-1", "cents", cents))
                .exchange().expectStatus().isEqualTo(status);
    }

    @Test
    void aRetryIsQueuedOnceAndAChangedOrderIsRefused() {
        String key = UUID.randomUUID().toString();
        send(key, 1999, 202);
        send(key, 1999, 200);
        send(key, 2999, 422);
    }

    @Test
    void burstWithRetriesAndWriterCrashesStoresEveryOrderOnce() {
        BurstRun.Result r = run(true, true);
        assertTrue(r.requests() > 600 && r.writerCrashes() > 0 && r.messagesRedelivered() > 0);
        assertEquals(600, r.accepted());
        assertEquals(600, r.rows());
        assertEquals(0, r.extraRows());
        assertEquals(0, r.lostOrders());
        assertEquals(r.trueCents(), r.storedCents());
    }

    @Test
    void withoutTheMergeACrashedBatchIsCountedTwice() {
        BurstRun.Result r = run(true, false);
        assertEquals(r.messagesRedelivered(), r.extraRows());
        assertTrue(r.extraRows() > 0);
        assertEquals(0, r.lostOrders());
    }

    @Test
    void withoutBothGuardsRetriesAreCountedToo() {
        BurstRun.Result r = run(false, false);
        assertEquals(r.requests() - 600 + r.messagesRedelivered(), r.extraRows());
    }

    @Test
    void aWrongSettingNamesTheField() {
        web.post().uri("/api/runs").bodyValue(Map.of("orders", 999999))
                .exchange().expectStatus().isBadRequest().expectBody().jsonPath("$.field").isEqualTo("orders");
    }
}
