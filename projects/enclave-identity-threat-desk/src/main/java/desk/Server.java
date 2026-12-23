package desk;

import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;

import java.io.IOException;
import java.net.InetSocketAddress;
import java.net.URLDecoder;
import java.nio.charset.StandardCharsets;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.Executors;
import java.util.concurrent.Semaphore;

public final class Server {
    static final int REPLAY_EVENTS = 100_000;
    private static final Map<String, String> STATIC = Map.of(
            "/", "text/html; charset=utf-8",
            "/app.js", "text/javascript; charset=utf-8",
            "/style.css", "text/css; charset=utf-8");

    private final Desk desk = new Desk();
    private final Semaphore replaySlot = new Semaphore(1);

    public static void main(String[] args) throws IOException {
        int port = Integer.parseInt(System.getenv().getOrDefault("PORT", "8080"));
        new Server().start(port);
        System.out.println("Listening on " + port);
    }

    HttpServer start(int port) throws IOException {
        var http = HttpServer.create(new InetSocketAddress(port), 0);
        http.setExecutor(Executors.newVirtualThreadPerTaskExecutor());
        http.createContext("/", this::handle);
        http.start();
        return http;
    }

    private void handle(HttpExchange x) throws IOException {
        try (x) {
            var path = x.getRequestURI().getPath();
            var get = x.getRequestMethod().equals("GET");
            if (get && path.equals("/health")) {
                json(x, 200, Map.of("status", "ok"));
            } else if (get && path.equals("/api/state")) {
                json(x, 200, state());
            } else if (get && STATIC.containsKey(path)) {
                var file = path.equals("/") ? "index.html" : path.substring(1);
                try (var in = Server.class.getResourceAsStream("/static/" + file)) {
                    send(x, 200, STATIC.get(path), in.readAllBytes());
                }
            } else if (!get && path.startsWith("/api/")) {
                post(x, path, query(x));
            } else {
                json(x, 404, Map.of("error", "Not found."));
            }
        }
    }

    private void post(HttpExchange x, String path, Map<String, String> q) throws IOException {
        try {
            switch (path) {
                case "/api/respond" -> desk.respond(q.getOrDefault("finding", ""));
                case "/api/advance" -> desk.advance();
                case "/api/reset" -> desk.reset();
                case "/api/rules" -> desk.rules(new Rules(
                        Integer.parseInt(q.getOrDefault("failures", "")), Integer.parseInt(q.getOrDefault("hosts", ""))));
                case "/api/verify" -> {
                    json(x, 200, verify(q.containsKey("tamper")));
                    return;
                }
                case "/api/replay" -> {
                    replay(x, Integer.parseInt(q.getOrDefault("threads", "4")));
                    return;
                }
                default -> {
                    json(x, 404, Map.of("error", "Not found."));
                    return;
                }
            }
            json(x, 200, state());
        } catch (NumberFormatException e) {
            json(x, 422, Map.of("error", "Enter a whole number."));
        } catch (IllegalArgumentException e) {
            json(x, 409, Map.of("error", e.getMessage()));
        }
    }

    private Map<String, Object> verify(boolean tamper) {
        var chain = new java.util.ArrayList<>(desk.auditEntries());
        if (chain.isEmpty()) {
            return Map.of("message", "The audit log is empty. Apply a response first.");
        }
        if (tamper) {
            var first = chain.getFirst();
            chain.set(0, new AuditLog.Entry(first.number(), first.clock(), "Nothing happened.", first.hash()));
        }
        int broken = AuditLog.firstBroken(chain);
        var what = tamper ? "A copy with entry 1 rewritten: " : "The log: ";
        return Map.of("message", broken == 0
                ? what + "all " + chain.size() + " entries match their hashes."
                : what + "chain broken at entry " + broken + ".");
    }

    private void replay(HttpExchange x, int threads) throws IOException {
        if (threads < 1 || threads > 16) {
            throw new IllegalArgumentException("Threads must be 1 to 16.");
        }
        if (!replaySlot.tryAcquire()) {
            json(x, 409, Map.of("error", "A replay is already running. Try again in a moment."));
            return;
        }
        try {
            var directory = desk.directory();
            var rules = desk.rules();
            var events = Scenario.volume(REPLAY_EVENTS, directory);
            var single = Pipeline.run(events, directory, rules, 1);
            long start = System.nanoTime();
            var many = Pipeline.run(events, directory, rules, threads);
            double seconds = (System.nanoTime() - start) / 1e9;
            json(x, 200, Map.of("events", events.size(), "threads", threads, "findings", many.size(),
                    "seconds", Math.round(seconds * 100) / 100.0,
                    "perSecond", Math.round(events.size() / seconds),
                    "identical", single.equals(many)));
        } finally {
            replaySlot.release();
        }
    }

    private Map<String, Object> state() {
        synchronized (desk) {
            var responses = desk.responses();
            var findings = desk.findings().stream().map(f -> {
                var m = new LinkedHashMap<String, Object>();
                m.put("id", f.id());
                m.put("identity", f.identity());
                m.put("kind", desk.directory().get(f.identity()).kind().name());
                m.put("title", f.type().label);
                m.put("time", new Event(f.minute(), "", Event.Type.SIGN_IN, "", "", "").clock());
                m.put("evidence", f.evidence());
                m.put("action", f.type().response.label);
                m.put("done", responses.containsKey(f.id()));
                return m;
            }).toList();
            var timeline = desk.timeline().stream().map(l -> Map.of(
                    "time", l.event().clock(), "identity", l.event().identity(),
                    "what", describe(l.event()), "outcome", l.outcome())).toList();
            var posture = Posture.check(Scenario.directory().values()).stream().map(i -> Map.of(
                    "identity", i.identity(), "severity", i.severity(), "problem", i.problem(), "fix", i.fix())).toList();
            List<Map<String, Object>> audit = desk.auditEntries().stream().map(e -> Map.<String, Object>of(
                    "number", e.number(), "time", e.clock(), "text", e.text(), "hash", e.hash().substring(0, 12))).toList();
            return Map.of("findings", findings, "timeline", timeline, "posture", posture, "audit", audit,
                    "advanced", desk.advanced(),
                    "rules", Map.of("failures", desk.rules().failuresBeforeSuccess(), "hosts", desk.rules().newHostsInWindow()));
        }
    }

    private static String describe(Event e) {
        return switch (e.type()) {
            case SIGN_IN_FAILED -> "Failed sign-in on " + e.host();
            case SIGN_IN -> "Signed in to " + e.host();
            case SESSION_USE -> "Used session " + e.session() + " from " + e.host();
            case ROLE_GRANT -> "Granted " + e.subject() + " to itself";
            case AGENT_CALL -> "Called " + e.subject() + " on " + e.host();
        };
    }

    private static Map<String, String> query(HttpExchange x) {
        var out = new LinkedHashMap<String, String>();
        var raw = x.getRequestURI().getRawQuery();
        if (raw != null) {
            for (var pair : raw.split("&")) {
                var kv = pair.split("=", 2);
                out.put(kv[0], kv.length < 2 ? "" : URLDecoder.decode(kv[1], StandardCharsets.UTF_8));
            }
        }
        return out;
    }

    private static void json(HttpExchange x, int status, Object body) throws IOException {
        send(x, status, "application/json", Json.write(body).getBytes(StandardCharsets.UTF_8));
    }

    private static void send(HttpExchange x, int status, String type, byte[] body) throws IOException {
        x.getResponseHeaders().set("Content-Type", type);
        x.getResponseHeaders().set("Content-Security-Policy", "default-src 'self'");
        x.getResponseHeaders().set("Cache-Control", "no-store");
        x.sendResponseHeaders(status, body.length);
        x.getResponseBody().write(body);
    }
}
