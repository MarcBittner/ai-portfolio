package mergecheck.web;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.sun.net.httpserver.HttpServer;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.Map;
import java.util.concurrent.atomic.AtomicReference;
import mergecheck.Bench;
import mergecheck.Workshop.Draft;
import org.junit.jupiter.api.Test;

class ModelWriterTest {
    static final ObjectMapper JSON = new ObjectMapper();
    static final Bench.Input INPUT = new Bench.Input("class H {}", "CREATE TABLE t (id INT)", "{\"id\":1}");
    static final Bench.Report REPORT = new Bench.Report(false, 2, 1, List.of(new Bench.Row("die", "The process dies halfway", 2, 1, "t 1: gone", "die:0:1")), List.of(), List.of());

    /** Asks a stand-in gateway that gives this answer. */
    static Draft ask(int status, String content, AtomicReference<String> seen) throws Exception {
        HttpServer server = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
        server.createContext("/v1/chat/completions", x -> {
            seen.set(x.getRequestHeaders().getFirst("Authorization") + " " + new String(x.getRequestBody().readAllBytes(), StandardCharsets.UTF_8));
            byte[] out = JSON.writeValueAsBytes(Map.of("choices", List.of(Map.of("message", Map.of("content", content)))));
            x.sendResponseHeaders(status, out.length);
            x.getResponseBody().write(out);
            x.close();
        });
        server.start();
        try {
            return new ModelWriter("http://127.0.0.1:" + server.getAddress().getPort() + "/v1/", "k", "m", JSON).write(INPUT, REPORT);
        } finally {
            server.stop(0);
        }
    }

    @Test
    void theModelGetsTheCodeAndTheFailedTrials() throws Exception {
        var seen = new AtomicReference<String>();
        Draft d = ask(200, "```json\n{\"title\":\"T\",\"why\":\"W\",\"source\":\"class H { }\",\"schema\":\"CREATE TABLE t (id INT)\"}\n```", seen);
        assertEquals("class H { }", d.source());
        assertNull(d.problem());
        assertTrue(seen.get().startsWith("Bearer k "));
        assertTrue(seen.get().contains("class H {}") && seen.get().contains("t 1: gone"));
    }

    @Test
    void aBadAnswerIsAProblemAndNoDraft() throws Exception {
        var seen = new AtomicReference<String>();
        for (Draft d : List.of(ask(500, "{}", seen), ask(200, "I cannot help", seen), ask(200, "{\"title\":\"only this\"}", seen), ask(200, "{broken}", seen))) {
            assertNull(d.source());
            assertNotNull(d.problem());
        }
    }

    @Test
    void aDeadOrWrongAddressIsAProblemAndNoError() {
        for (String url : List.of("http://127.0.0.1:1", "not an address")) {
            assertEquals("The language model did not answer.", new ModelWriter(url, "", "m", JSON).write(INPUT, REPORT).problem());
        }
        assertFalse(new ModelWriter(" ", "", "m", JSON).connected());
    }

    @Test
    void theHourHasALimit() {
        var writer = new ModelWriter("http://127.0.0.1:1", "", "m", JSON);
        for (int i = 0; i < ModelWriter.CALLS_AN_HOUR; i++) writer.write(INPUT, REPORT);
        assertEquals("The language model has reached its hourly limit.", writer.write(INPUT, REPORT).problem());
    }
}
