package app;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;

class ServerTest {
    static Server server;
    static final HttpClient HTTP = HttpClient.newHttpClient();

    @BeforeAll
    static void start() throws Exception {
        server = Server.start(0, Fixtures.HOME, Fixtures.JARS, null);
    }

    @AfterAll
    static void stop() {
        server.close();
    }

    private static HttpResponse<String> send(String method, String path, String body) throws Exception {
        HttpRequest request = HttpRequest.newBuilder(URI.create("http://127.0.0.1:" + server.port() + path))
                .method(method, body == null ? HttpRequest.BodyPublishers.noBody()
                        : HttpRequest.BodyPublishers.ofString(body))
                .build();
        return HTTP.send(request, HttpResponse.BodyHandlers.ofString());
    }

    @Test
    void answersHealthPageMapAndRun() throws Exception {
        assertEquals(200, send("GET", "/health", null).statusCode());
        assertTrue(send("GET", "/", null).body().contains("Run before and after"));
        assertTrue(send("GET", "/api/map?upgrade=ldap", null).body().contains("NightlyPosting"));
        assertTrue(send("POST", "/api/run", "{\"mapping\":\"listed\"}").body().contains("\"passed\":false"));
        assertTrue(send("POST", "/api/run", "{\"mapping\":\"reached\"}").body().contains("\"passed\":true"));
    }

    @Test
    void refusesWhatItDoesNotKnow() throws Exception {
        assertEquals(422, send("POST", "/api/run", "{\"mapping\":\"mine\"}").statusCode());
        assertEquals(422, send("POST", "/api/run", "not json").statusCode());
        assertEquals(413, send("POST", "/api/run", "x".repeat(2000)).statusCode());
        assertEquals(422, send("GET", "/api/map?upgrade=other", null).statusCode());
        assertEquals(405, send("GET", "/api/run", null).statusCode());
        assertEquals(404, send("GET", "/api/source?file=../../etc/passwd", null).statusCode());
        assertEquals(404, send("GET", "/api/source?file=/etc/passwd", null).statusCode());
        assertEquals(200, send("GET", "/api/source?file=claims/web/PaymentHandler.java", null).statusCode());
        assertEquals(404, send("GET", "/nothing", null).statusCode());
    }
}
