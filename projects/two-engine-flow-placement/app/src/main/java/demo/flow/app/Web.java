package demo.flow.app;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import demo.flow.engine.Engine;
import demo.flow.engine.Side;
import demo.flow.newer.CamelEngine;
import demo.flow.older.StepGateway;
import java.io.IOException;
import java.io.InputStream;
import java.net.InetSocketAddress;
import java.net.URLDecoder;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.security.SecureRandom;
import java.util.HashMap;
import java.util.HexFormat;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.Executors;

/** The page and the few calls it makes. */
public final class Web implements AutoCloseable {

    private static final int VISITORS = 60;
    private static final int BODY_LIMIT = 1024;
    private static final int QUERY_LIMIT = 40;
    private static final Map<String, String> FILES = Map.of("/", "index.html", "/app.js", "app.js",
            "/style.css", "style.css");
    private static final Map<String, String> TYPES = Map.of("index.html", "text/html; charset=utf-8",
            "app.js", "text/javascript; charset=utf-8", "style.css", "text/css; charset=utf-8");

    private final ObjectMapper json = new ObjectMapper();
    private final SecureRandom random = new SecureRandom();
    private final CamelEngine newer = new CamelEngine();
    private final Map<Side, Engine> engines;
    private final Path dir;
    private final HttpServer server;
    private final Map<String, Desk> desks;

    public Web(int port, Path dir) throws IOException {
        this.dir = dir;
        Desk.delete(dir);
        engines = Map.of(Side.OLDER, new StepGateway(dir.resolve("waiting")), Side.NEWER, newer);
        desks = new LinkedHashMap<>(16, 0.75f, true) {
            @Override
            protected boolean removeEldestEntry(Map.Entry<String, Desk> eldest) {
                if (size() <= VISITORS) {
                    return false;
                }
                eldest.getValue().reset();
                return true;
            }
        };
        server = HttpServer.create(new InetSocketAddress(port), 0);
        // Few threads: each run holds messages in memory, and the container is small.
        server.setExecutor(Executors.newFixedThreadPool(4));
        server.createContext("/", this::handle);
        server.start();
    }

    public int port() {
        return server.getAddress().getPort();
    }

    @Override
    public void close() {
        server.stop(0);
        newer.close();
    }

    private void handle(HttpExchange exchange) throws IOException {
        try (exchange) {
            String path = exchange.getRequestURI().getPath();
            String method = exchange.getRequestMethod();
            boolean get = method.equals("GET") || method.equals("HEAD");
            if (get && path.equals("/health")) {
                send(exchange, 200, "text/plain", "ok".getBytes(StandardCharsets.UTF_8));
            } else if (get && FILES.containsKey(path)) {
                file(exchange, FILES.get(path));
            } else if (path.startsWith("/api/")) {
                api(exchange, path.substring(5), get);
            } else {
                error(exchange, 404, "There is nothing at this address.");
            }
        }
    }

    private void file(HttpExchange exchange, String name) throws IOException {
        try (InputStream in = Web.class.getResourceAsStream("/static/" + name)) {
            send(exchange, 200, TYPES.get(name), in.readAllBytes());
        }
    }

    private void api(HttpExchange exchange, String call, boolean get) throws IOException {
        List<String> reads = List.of("state", "trace");
        List<String> writes = List.of("flow", "fact", "run", "decide", "move", "repair", "back", "reset");
        if (!reads.contains(call) && !writes.contains(call)) {
            error(exchange, 404, "There is nothing at this address.");
            return;
        }
        if (reads.contains(call) != get) {
            error(exchange, 405, "Wrong method for this address.");
            return;
        }
        byte[] body = get ? new byte[0] : exchange.getRequestBody().readNBytes(BODY_LIMIT + 1);
        if (body.length > BODY_LIMIT) {
            error(exchange, 413, "Too long.");
            return;
        }
        try {
            Map<String, String> form = form(get ? exchange.getRequestURI().getRawQuery()
                    : new String(body, StandardCharsets.UTF_8));
            Desk desk = desk(exchange);
            switch (call) {
                case "flow" -> desk.select(form.getOrDefault("flow", ""));
                case "fact" -> desk.change(form.getOrDefault("name", ""), form.getOrDefault("value", ""));
                case "run" -> desk.run();
                case "decide" -> desk.decide(form.getOrDefault("choice", ""));
                case "move" -> desk.move();
                case "repair" -> desk.repair();
                case "back" -> desk.back();
                case "reset" -> desk.reset();
                case "trace" -> {
                    String query = form.getOrDefault("q", "").strip();
                    if (query.length() > QUERY_LIMIT) {
                        error(exchange, 413, "That is longer than any order number.");
                    } else {
                        reply(exchange, 200, desk.search(query));
                    }
                    return;
                }
                default -> {
                }
            }
            reply(exchange, 200, desk.view());
        } catch (Desk.NotNow notNow) {
            error(exchange, 409, notNow.getMessage());
        } catch (IllegalArgumentException invalid) {
            error(exchange, 422, "That value is not one of the choices.");
        } catch (RuntimeException failure) {
            failure.printStackTrace();
            error(exchange, 500, "Something went wrong. Press Reset sample data.");
        }
    }

    private static Map<String, String> form(String text) {
        Map<String, String> form = new HashMap<>();
        if (text != null) {
            for (String pair : text.split("&")) {
                int equals = pair.indexOf('=');
                if (equals > 0) {
                    form.put(URLDecoder.decode(pair.substring(0, equals), StandardCharsets.UTF_8),
                            URLDecoder.decode(pair.substring(equals + 1), StandardCharsets.UTF_8));
                }
            }
        }
        return form;
    }

    private Desk desk(HttpExchange exchange) {
        String cookie = exchange.getRequestHeaders().getFirst("Cookie");
        String id = null;
        if (cookie != null) {
            for (String part : cookie.split(";")) {
                if (part.strip().startsWith("visit=")) {
                    id = part.strip().substring(6);
                }
            }
        }
        synchronized (desks) {
            Desk desk = id == null ? null : desks.get(id);
            if (desk == null) {
                byte[] bytes = new byte[16];
                random.nextBytes(bytes);
                // Always a name made here, so that a cookie can never choose a folder.
                id = HexFormat.of().formatHex(bytes);
                desk = new Desk(dir.resolve("visit-" + id), engines);
                desks.put(id, desk);
                exchange.getResponseHeaders().add("Set-Cookie", "visit=" + id + "; Path=/; HttpOnly; SameSite=Lax");
            }
            return desk;
        }
    }

    private void reply(HttpExchange exchange, int status, Object value) throws IOException {
        send(exchange, status, "application/json", json.writeValueAsBytes(value));
    }

    private void error(HttpExchange exchange, int status, String message) throws IOException {
        reply(exchange, status, Map.of("error", message));
    }

    private static void send(HttpExchange exchange, int status, String type, byte[] body) throws IOException {
        exchange.getResponseHeaders().set("Content-Type", type);
        exchange.getResponseHeaders().set("Cache-Control", "no-store");
        exchange.getResponseHeaders().set("X-Content-Type-Options", "nosniff");
        boolean head = exchange.getRequestMethod().equals("HEAD");
        exchange.sendResponseHeaders(status, head ? -1 : body.length);
        if (!head) {
            exchange.getResponseBody().write(body);
        }
    }
}
