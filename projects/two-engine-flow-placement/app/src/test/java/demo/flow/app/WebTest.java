package demo.flow.app;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.net.CookieManager;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.file.Path;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class WebTest {

    @TempDir
    Path dir;

    private Web web;

    @BeforeEach
    void start() throws Exception {
        web = new Web(0, dir.resolve("visits"));
    }

    @AfterEach
    void stop() {
        web.close();
    }

    private static HttpClient visitor() {
        return HttpClient.newBuilder().cookieHandler(new CookieManager()).build();
    }

    private HttpResponse<String> call(HttpClient visitor, String path, String form) throws Exception {
        HttpRequest.Builder request = HttpRequest.newBuilder(URI.create("http://localhost:" + web.port() + path));
        if (form != null) {
            request.POST(HttpRequest.BodyPublishers.ofString(form));
        }
        return visitor.send(request.build(), HttpResponse.BodyHandlers.ofString());
    }

    private JsonNode ok(HttpClient visitor, String path, String form) throws Exception {
        HttpResponse<String> response = call(visitor, path, form);
        assertEquals(200, response.statusCode(), response.body());
        return new ObjectMapper().readTree(response.body());
    }

    @Test
    void healthAndThePage() throws Exception {
        assertEquals(200, call(visitor(), "/health", null).statusCode());
        assertTrue(call(visitor(), "/", null).body().contains("Run it on both"));
        assertEquals(404, call(visitor(), "/api/nothing", null).statusCode());
        assertEquals(405, call(visitor(), "/api/run", null).statusCode());
        assertEquals(413, call(visitor(), "/api/flow", "flow=" + "x".repeat(2000)).statusCode());
        assertEquals(422, call(visitor(), "/api/flow", "flow=nothing").statusCode());
    }

    @Test
    void theWholeWayForPurchaseOrders() throws Exception {
        HttpClient one = visitor();
        assertEquals("Move it to the newer platform", ok(one, "/api/state", null).at("/verdict/sentence").asText());
        assertEquals(409, call(one, "/api/move", "").statusCode(), "not before a run");

        JsonNode run = ok(one, "/api/run", "").at("/run");
        assertEquals(24, run.get("messages").asInt());
        assertEquals(23, run.get("same").asInt());
        assertEquals(409, call(one, "/api/move", "").statusCode(), "not before the unit is decided");
        assertEquals(0, ok(one, "/api/decide", "choice=keep").at("/run/different").size());
        assertEquals(1, ok(one, "/api/decide", "choice=correct").at("/run/different").size());

        JsonNode move = ok(one, "/api/move", "").at("/move");
        assertEquals("PO-7105", move.at("/held/number").asText());
        assertTrue(move.at("/held/answer").asText().contains("AK5*R*4"));
        assertEquals(0, move.get("doubled").asInt());
        assertTrue(move.get("missing").asInt() > 0);

        move = ok(one, "/api/repair", "").at("/move");
        assertEquals(12, move.get("sent").asInt());
        assertEquals(12, move.get("delivered").asInt());
        assertEquals(0, move.get("doubled").asInt());
        assertEquals(0, move.get("missing").asInt());
        assertTrue(move.get("ordered").asBoolean());
        assertTrue(move.at("/rows").toString().contains("5 CA"), "cases arrive as cases");

        JsonNode trace = ok(one, "/api/trace?q=PO-7105", null);
        assertEquals("delivered", trace.get("now").asText());
        assertTrue(trace.toString().contains("Stopped:"));

        move = ok(one, "/api/back", "").at("/move");
        assertEquals(15, move.get("delivered").asInt());
        assertTrue(move.get("ordered").asBoolean());
        assertEquals(409, call(one, "/api/back", "").statusCode());
    }

    @Test
    void theOtherMovableFlowsMoveToo() throws Exception {
        for (String flow : new String[] {"ship", "price"}) {
            HttpClient one = visitor();
            ok(one, "/api/flow", "flow=" + flow);
            ok(one, "/api/run", "");
            assertTrue(ok(one, "/api/move", "").at("/move/held/why").asText().contains("missing"), flow);
            JsonNode move = ok(one, "/api/repair", "").at("/move");
            assertEquals(12, move.get("delivered").asInt(), flow);
            assertEquals(0, move.get("missing").asInt(), flow);
        }
    }

    @Test
    void aFlowThatChangedFactsMakeMovableCanBeMovedToo() throws Exception {
        String[][] changes = {
            {"stock", "protocol=API"},
            {"drawings", "protocol=API", "size=4096", "answer=MINUTES"}};
        for (String[] change : changes) {
            HttpClient one = visitor();
            ok(one, "/api/flow", "flow=" + change[0]);
            for (int i = 1; i < change.length; i++) {
                String[] fact = change[i].split("=");
                ok(one, "/api/fact", "name=" + fact[0] + "&value=" + fact[1]);
            }
            ok(one, "/api/run", "");
            JsonNode move = ok(one, "/api/move", "").at("/move");
            assertTrue(move.at("/held/why").asText().contains("missing"), change[0]);
            assertEquals("Your team", move.at("/held/who").asText().split(":")[0]);
            move = ok(one, "/api/repair", "").at("/move");
            assertEquals(12, move.get("delivered").asInt(), change[0]);
            assertEquals(0, move.get("missing").asInt(), change[0]);
            assertTrue(move.get("ordered").asBoolean(), change[0] + " order kept");
        }
    }

    @Test
    void everyFlowRunsOnBothAndTwoVisitorsDoNotSeeEachOther() throws Exception {
        HttpClient one = visitor();
        HttpClient two = visitor();
        for (Flow flow : Flow.values()) {
            ok(one, "/api/flow", "flow=" + flow.id);
            assertTrue(ok(one, "/api/run", "").at("/run/messages").asInt() > 0, flow.id);
        }
        ok(one, "/api/flow", "flow=orders");
        JsonNode changed = ok(one, "/api/fact", "name=answer&value=NEXT_DAY");
        assertEquals("STAY", changed.at("/verdict/kind").asText());
        assertTrue(changed.at("/verdict/changed").asText().contains("Rule H now applies"));
        assertEquals("MOVE", ok(two, "/api/state", null).at("/verdict/kind").asText());
        assertEquals("MOVE", ok(one, "/api/reset", "").at("/verdict/kind").asText());
    }
}
