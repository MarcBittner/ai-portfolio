package courtcutover;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.io.UncheckedIOException;
import java.net.InetSocketAddress;
import java.net.URLDecoder;
import java.nio.charset.StandardCharsets;
import java.util.HashMap;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.Executors;

public final class Web {
    private static final ObjectMapper JSON = new ObjectMapper();

    static String resource(String path) {
        try (var in = Web.class.getResourceAsStream(path)) {
            return new String(in.readAllBytes(), StandardCharsets.UTF_8);
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
    }

    public static void main(String[] args) throws IOException {
        start(Integer.parseInt(System.getenv().getOrDefault("PORT", "8080")));
    }

    static HttpServer start(int port) throws IOException {
        var server = HttpServer.create(new InetSocketAddress(port), 0);
        server.createContext("/", Web::handle);
        server.setExecutor(Executors.newFixedThreadPool(4));
        server.start();
        return server;
    }

    private static void handle(HttpExchange x) throws IOException {
        try {
            var query = params(x.getRequestURI().getRawQuery());
            var fixes = Set.of(query.getOrDefault("fix", "").split(","));
            switch (x.getRequestURI().getPath()) {
                case "/" -> send(x, 200, "text/html; charset=utf-8", resource("/web/index.html"));
                case "/health" -> json(x, 200, Map.of("status", "ok"));
                case "/api/conversion" -> {
                    try (var c = new Conversion(fixes)) {
                        json(x, 200, c.report());
                    }
                }
                case "/api/rules" -> json(x, 200, Rules.run(
                        days(query, "custodyDays", Rules.CUSTODY_DAYS), days(query, "releasedDays", Rules.RELEASED_DAYS)));
                case "/api/notice" -> {
                    try (var c = new Conversion(fixes)) {
                        json(x, 200, Notices.build(c, query.getOrDefault("case", "")));
                    }
                }
                default -> json(x, 404, Map.of("error", "not found"));
            }
        } catch (IllegalArgumentException e) {
            json(x, 400, Map.of("error", "bad request"));
        } catch (Exception e) {
            e.printStackTrace();
            json(x, 500, Map.of("error", "server error"));
        } finally {
            x.close();
        }
    }

    private static int days(Map<String, String> query, String key, int fallback) {
        int n = query.containsKey(key) ? Integer.parseInt(query.get(key)) : fallback;
        if (n < 0 || n > 365) throw new IllegalArgumentException(key);
        return n;
    }

    private static Map<String, String> params(String raw) {
        var out = new HashMap<String, String>();
        if (raw == null) return out;
        for (var pair : raw.split("&")) {
            var kv = pair.split("=", 2);
            if (kv.length == 2) out.put(kv[0], URLDecoder.decode(kv[1], StandardCharsets.UTF_8));
        }
        return out;
    }

    private static void json(HttpExchange x, int status, Object body) throws IOException {
        send(x, status, "application/json", JSON.writeValueAsString(body));
    }

    private static void send(HttpExchange x, int status, String type, String body) throws IOException {
        byte[] bytes = body.getBytes(StandardCharsets.UTF_8);
        x.getResponseHeaders().set("Content-Type", type);
        x.sendResponseHeaders(status, bytes.length);
        x.getResponseBody().write(bytes);
    }
}
