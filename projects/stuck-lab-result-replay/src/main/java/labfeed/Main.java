package labfeed;

import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.sql.Connection;
import java.sql.SQLException;
import java.util.Map;
import java.util.concurrent.Executors;

public final class Main {
    private static final int MOST_REQUEST_BYTES = 4096;
    private static final Map<String, String> TYPES = Map.of("html", "text/html; charset=utf-8", "js", "text/javascript; charset=utf-8",
            "css", "text/css; charset=utf-8", "ico", "image/x-icon", "svg", "image/svg+xml", "txt", "text/plain; charset=utf-8");

    private final Api api;
    private final Path web;
    private final String bootstrap;
    private final String database;

    private Main(Api api, Path web, String bootstrap, String database) {
        this.api = api;
        this.web = web;
        this.bootstrap = bootstrap;
        this.database = database;
    }

    private static String env(String name, String fallback) {
        String value = System.getenv(name);
        return value == null || value.isBlank() ? fallback : value;
    }

    public static void main(String[] args) throws Exception {
        String bootstrap = env("KAFKA_BOOTSTRAP", "127.0.0.1:9092");
        String database = env("DATABASE_URL", "postgres://app@127.0.0.1:5432/postgres");
        try (Connection c = Store.connect(database, "api-schema")) {
            Store.createSchema(c);
        }
        Incidents incidents = new Incidents(bootstrap, database);
        HttpServer server = serve(Integer.parseInt(env("PORT", "8080")), Path.of(env("WEB_DIST", "web/dist/web/browser")),
                bootstrap, database, incidents);
        // Health answers from the first moment; the first incident waits for the broker.
        while (!Feed.reachable(bootstrap)) {
            Thread.sleep(500);
        }
        incidents.start();
        Runtime.getRuntime().addShutdownHook(new Thread(() -> {
            server.stop(0);
            incidents.closeAll();
        }));
    }

    static HttpServer serve(int port, Path web, String bootstrap, String database, Incidents incidents) throws IOException {
        Main main = new Main(new Api(incidents), web.toAbsolutePath().normalize(), bootstrap, database);
        HttpServer server = HttpServer.create(new InetSocketAddress(port), 32);
        server.setExecutor(Executors.newFixedThreadPool(6));
        server.createContext("/", main::handle);
        server.start();
        return server;
    }

    private void handle(HttpExchange x) throws IOException {
        try (x) {
            String path = x.getRequestURI().getPath();
            if (path.equals("/health")) {
                health(x);
            } else if (path.equals("/graphql")) {
                graphql(x);
            } else {
                file(x, path);
            }
        } catch (RuntimeException e) {
            e.printStackTrace();
            send(x, 500, "application/json", "{\"errors\":[{\"message\":\"the request failed\"}]}".getBytes(StandardCharsets.UTF_8));
        }
    }

    private void health(HttpExchange x) throws IOException {
        boolean database;
        try (Connection c = Store.connect(this.database, "health")) {
            database = c.isValid(2);
        } catch (SQLException e) {
            database = false;
        }
        boolean broker = Feed.reachable(bootstrap);
        send(x, database && broker ? 200 : 503, "application/json",
                Json.write(Map.of("database", database, "broker", broker)).getBytes(StandardCharsets.UTF_8));
    }

    private void graphql(HttpExchange x) throws IOException {
        if (!x.getRequestMethod().equals("POST")) {
            send(x, 405, "text/plain", "POST only".getBytes(StandardCharsets.UTF_8));
            return;
        }
        byte[] body;
        try (InputStream in = x.getRequestBody()) {
            body = in.readNBytes(MOST_REQUEST_BYTES + 1);
        }
        Map<String, Object> request = body.length > MOST_REQUEST_BYTES ? null : Json.read(new String(body, StandardCharsets.UTF_8));
        if (request == null) {
            send(x, body.length > MOST_REQUEST_BYTES ? 413 : 400, "application/json",
                    "{\"errors\":[{\"message\":\"not a request\"}]}".getBytes(StandardCharsets.UTF_8));
            return;
        }
        send(x, 200, "application/json", Json.write(api.execute(request)).getBytes(StandardCharsets.UTF_8));
    }

    private void file(HttpExchange x, String path) throws IOException {
        Path file = web.resolve(path.equals("/") ? "index.html" : path.substring(1)).normalize();
        if (!file.startsWith(web) || !Files.isRegularFile(file)) {
            send(x, 404, "text/plain", "not found".getBytes(StandardCharsets.UTF_8));
            return;
        }
        String name = file.getFileName().toString();
        send(x, 200, TYPES.getOrDefault(name.substring(name.lastIndexOf('.') + 1), "application/octet-stream"), Files.readAllBytes(file));
    }

    private static void send(HttpExchange x, int status, String type, byte[] body) throws IOException {
        x.getResponseHeaders().set("Content-Type", type);
        x.getResponseHeaders().set("X-Content-Type-Options", "nosniff");
        x.getResponseHeaders().set("Cache-Control", "no-cache");
        x.sendResponseHeaders(status, body.length);
        try (OutputStream out = x.getResponseBody()) {
            out.write(body);
        }
    }
}
