package app;

import app.compare.Comparison;
import app.map.CodeMap;
import app.map.MapReader;
import app.notes.Notes;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.io.InputStream;
import java.net.InetSocketAddress;
import java.net.URLDecoder;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Semaphore;
import java.util.stream.Stream;

/** The page and its three calls. It keeps nothing about a visitor. */
public final class Server implements AutoCloseable {
    private static final int BODY_LIMIT = 1024;
    private static final ObjectMapper JSON = new ObjectMapper();
    private static final Map<String, String> MAPPINGS = Map.of(
            "listed", "Only the groups each person is listed in",
            "reached", "Listed groups and the groups reached through them",
            "merged", "Reached groups, with the 10K and 50K approval groups merged");
    private static final Map<String, String> PAGES = Map.of(
            "/", "index.html", "/app.js", "app.js", "/style.css", "style.css");

    private final HttpServer http;
    private final ExecutorService threads = Executors.newFixedThreadPool(8);
    private final Comparison comparison;
    private final CodeMap map;
    private final Notes notes;
    private final String tokenGroupsLine;
    /** Only these files can be shown, each under the name the map uses for it. */
    private final Map<String, Path> sources = new LinkedHashMap<>();
    private final Map<String, Notes.Written> written = new ConcurrentHashMap<>();
    private final Semaphore runs = new Semaphore(2, true);

    private Server(int port, Path home, Path jars, String gateway) throws IOException {
        comparison = new Comparison(home, jars);
        map = MapReader.read(home);
        notes = new Notes(gateway);
        tokenGroupsLine = MapReader.tokenGroupsLine(home);
        list(home.resolve("claims-app/src"), "");
        list(home.resolve("claims-app/config"), "config/");
        list(home.resolve("claims-upgrade/src"), "upgrade/");
        list(home.resolve("skills"), "skills/");
        http = HttpServer.create(new InetSocketAddress(port), 32);
        http.createContext("/", this::handle);
        http.setExecutor(threads);
        http.start();
    }

    public static Server start(int port, Path home, Path jars, String gateway) throws IOException {
        return new Server(port, home, jars, gateway);
    }

    public int port() {
        return http.getAddress().getPort();
    }

    @Override
    public void close() {
        http.stop(0);
        threads.shutdown();
        try {
            comparison.close();
        } catch (IOException e) {
            throw new java.io.UncheckedIOException(e);
        }
    }

    public static void main(String[] args) throws IOException {
        Path home = Path.of(System.getenv().getOrDefault("APP_HOME", ".")).toAbsolutePath().normalize();
        Path jars = Path.of(System.getenv().getOrDefault("CLAIMS_JARS", home.resolve("build/claims").toString()));
        int port = Integer.parseInt(System.getenv().getOrDefault("PORT", "8080"));
        start(port, home, jars, System.getenv("LLM_GATEWAY_URL"));
        System.out.println("listening on " + port);
    }

    private void list(Path root, String prefix) throws IOException {
        try (Stream<Path> files = Files.walk(root)) {
            files.filter(Files::isRegularFile).sorted()
                    .forEach(f -> sources.put(prefix + root.relativize(f).toString().replace('\\', '/'), f));
        }
    }

    private void handle(HttpExchange exchange) throws IOException {
        try (exchange) {
            String path = exchange.getRequestURI().getPath();
            String method = exchange.getRequestMethod();
            boolean run = path.equals("/api/run");
            boolean known = run || PAGES.containsKey(path)
                    || List.of("/health", "/api/map", "/api/source").contains(path);
            if (!known) {
                json(exchange, 404, Map.of("error", "There is no such page."));
            } else if (!method.equals(run ? "POST" : "GET")) {
                json(exchange, 405, Map.of("error", "That method is not used here."));
            } else if (run) {
                run(exchange);
            } else if (path.equals("/health")) {
                send(exchange, 200, "text/plain", "ok".getBytes(StandardCharsets.UTF_8));
            } else if (path.equals("/api/map")) {
                map(exchange, query(exchange, "upgrade"));
            } else if (path.equals("/api/source")) {
                source(exchange, query(exchange, "file"));
            } else {
                page(exchange, PAGES.get(path));
            }
        } catch (Exception e) {
            e.printStackTrace();
            json(exchange, 500, Map.of("error", "Something went wrong here. Press Reset sample data and try again."));
        }
    }

    private static String query(HttpExchange exchange, String name) {
        String raw = exchange.getRequestURI().getRawQuery();
        if (raw != null) {
            for (String pair : raw.split("&")) {
                String[] parts = pair.split("=", 2);
                if (parts.length == 2 && parts[0].equals(name)) {
                    try {
                        return URLDecoder.decode(parts[1], StandardCharsets.UTF_8);
                    } catch (IllegalArgumentException e) {
                        return "";
                    }
                }
            }
        }
        return "";
    }

    private void page(HttpExchange exchange, String name) throws IOException {
        try (InputStream in = Server.class.getResourceAsStream("/static/" + name)) {
            String type = name.endsWith(".js") ? "text/javascript" : name.endsWith(".css") ? "text/css" : "text/html";
            send(exchange, 200, type + "; charset=utf-8", in.readAllBytes());
        }
    }

    private void map(HttpExchange exchange, String upgrade) throws IOException {
        if (!CodeMap.UPGRADES.contains(upgrade)) {
            json(exchange, 422, Map.of("error", "Pick one of the listed changes."));
            return;
        }
        Notes.Written note = written.computeIfAbsent(upgrade, u -> notes.write(map, u));
        Map<String, Object> answer = new LinkedHashMap<>();
        answer.put("tables", map.tables());
        answer.put("parts", map.parts());
        answer.put("entries", map.entries());
        answer.put("access", map.access());
        answer.put("checks", map.checks());
        answer.put("notRead", map.notRead());
        answer.put("reach", map.reach(upgrade));
        answer.put("pieces", map.pieces(upgrade));
        answer.put("noteSource", note.source());
        answer.put("notes", note.notes());
        answer.put("notesDropped", note.dropped());
        json(exchange, 200, answer);
    }

    private void source(HttpExchange exchange, String name) throws IOException {
        Path file = sources.get(name);
        if (file == null) {
            json(exchange, 404, Map.of("error", "That file is not part of the example."));
            return;
        }
        json(exchange, 200, Map.of("file", name, "lines", Files.readAllLines(file)));
    }

    private void run(HttpExchange exchange) throws Exception {
        byte[] body = exchange.getRequestBody().readNBytes(BODY_LIMIT + 1);
        if (body.length > BODY_LIMIT) {
            json(exchange, 413, Map.of("error", "That request is too long."));
            return;
        }
        String mapping;
        try {
            mapping = JSON.readTree(body).path("mapping").asText();
        } catch (IOException e) {
            mapping = "";
        }
        if (!MAPPINGS.containsKey(mapping)) {
            json(exchange, 422, Map.of("error", "Pick one of the listed ways to write groups."));
            return;
        }
        Comparison.Result result;
        runs.acquire();
        try {
            result = comparison.run(mapping, true);
        } finally {
            runs.release();
        }
        Map<String, Object> answer = new LinkedHashMap<>();
        answer.put("passed", result.passed());
        answer.put("mapping", MAPPINGS.get(mapping));
        answer.put("cells", result.cells());
        answer.put("differences", result.differences());
        answer.put("tokenChecks", result.tokenChecks());
        answer.put("people", result.people());
        List<String> walk = new ArrayList<>();
        map.reach("ldap").marks().stream().filter(m -> m.why().equals("follows groups inside groups"))
                .forEach(m -> walk.add(m.file() + ":" + m.line()));
        answer.put("oldGroupsLine", walk.isEmpty() ? "" : walk.get(0));
        answer.put("newGroupsLine", tokenGroupsLine);
        json(exchange, 200, answer);
    }

    private static void json(HttpExchange exchange, int status, Object value) throws IOException {
        send(exchange, status, "application/json; charset=utf-8", JSON.writeValueAsBytes(value));
    }

    private static void send(HttpExchange exchange, int status, String type, byte[] body) throws IOException {
        exchange.getResponseHeaders().set("content-type", type);
        exchange.getResponseHeaders().set("x-content-type-options", "nosniff");
        exchange.getResponseHeaders().set("cache-control", "no-store");
        exchange.getResponseHeaders().set("content-security-policy",
                "default-src 'self'; img-src 'self' data:; base-uri 'none'; form-action 'none'");
        exchange.sendResponseHeaders(status, body.length);
        exchange.getResponseBody().write(body);
    }
}
