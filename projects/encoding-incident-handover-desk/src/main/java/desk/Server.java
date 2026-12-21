package desk;

import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.io.InputStream;
import java.net.InetSocketAddress;
import java.net.URLDecoder;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

public final class Server {
    static final List<Incident> custom = new ArrayList<>();

    static synchronized List<Incident> all() {
        List<Incident> l = new ArrayList<>(Samples.SHIFT);
        l.addAll(custom);
        return l;
    }

    public static void main(String[] args) throws IOException {
        int port = Integer.parseInt(System.getenv().getOrDefault("PORT", "8080"));
        HttpServer s = HttpServer.create(new InetSocketAddress(port), 0);
        s.createContext("/", Server::route);
        s.start();
        System.out.println("listening on " + port);
    }

    static void route(HttpExchange x) throws IOException {
        try {
            String path = x.getRequestURI().getPath();
            String method = x.getRequestMethod();
            if (path.equals("/health")) send(x, 200, "text/plain", "ok");
            else if (path.equals("/api/incidents")) send(x, 200, "application/json", Json.of(all()));
            else if (path.startsWith("/api/triage/") && method.equals("GET")) {
                String id = path.substring("/api/triage/".length());
                List<Incident> all = all();
                Incident i = all.stream().filter(o -> o.id().equals(id)).findFirst().orElse(null);
                if (i == null) send(x, 404, "application/json", "{\"error\":\"unknown incident\"}");
                else send(x, 200, "application/json", Json.of(Triage.decide(i, all)));
            } else if (path.equals("/api/submit") && method.equals("POST")) {
                Map<String, String> f = form(x.getRequestBody());
                Incident i = parse(f);
                synchronized (Server.class) {
                    if (custom.size() >= 20) custom.remove(0);
                    custom.add(i);
                }
                send(x, 200, "application/json", Json.of(Triage.decide(i, all())));
            } else if (path.equals("/api/handover")) send(x, 200, "application/json", Json.of(Map.of("markdown", Report.handover(all()))));
            else if (path.equals("/api/learnings")) send(x, 200, "application/json", Json.of(Report.learnings(all())));
            else if (path.equals("/api/reset") && method.equals("POST")) {
                synchronized (Server.class) { custom.clear(); }
                send(x, 200, "application/json", "{\"ok\":true}");
            } else if (path.equals("/") || path.equals("/index.html")) asset(x, "index.html", "text/html; charset=utf-8");
            else send(x, 404, "text/plain", "not found");
        } catch (IllegalArgumentException e) {
            send(x, 400, "application/json", Json.of(Map.of("error", e.getMessage())));
        }
    }

    static Incident parse(Map<String, String> f) {
        String code = clean(f.getOrDefault("code", ""), 40).toUpperCase().replaceAll("[^A-Z0-9_]", "_");
        if (code.isEmpty()) throw new IllegalArgumentException("error code is required");
        String tier = f.getOrDefault("tier", "growth");
        String kind = f.getOrDefault("kind", "vod");
        if (!List.of("enterprise", "growth", "starter").contains(tier) || !List.of("vod", "live").contains(kind))
            throw new IllegalArgumentException("tier or kind not recognised");
        int minutes;
        try {
            minutes = Math.max(0, Math.min(10000, Integer.parseInt(f.getOrDefault("minutes", "0").trim())));
        } catch (NumberFormatException e) {
            throw new IllegalArgumentException("minutes must be a number");
        }
        String acct = clean(f.getOrDefault("account", "New account"), 40);
        return new Incident("INC-" + (3000 + custom.size() + 1), acct.isEmpty() ? "New account" : acct, tier, kind,
            clean(f.getOrDefault("codec", "H.264"), 10), code, clean(f.getOrDefault("message", ""), 300), minutes,
            f.getOrDefault("viewerImpact", "").equals("on") || f.getOrDefault("viewerImpact", "").equals("true"), "open");
    }

    static String clean(String s, int max) {
        String t = s.replaceAll("[\\p{Cntrl}<>]", " ").trim();
        return t.length() > max ? t.substring(0, max) : t;
    }

    static Map<String, String> form(InputStream in) throws IOException {
        String body = new String(in.readNBytes(8192), StandardCharsets.UTF_8);
        Map<String, String> m = new HashMap<>();
        for (String kv : body.split("&")) {
            int e = kv.indexOf('=');
            if (e > 0) m.put(URLDecoder.decode(kv.substring(0, e), StandardCharsets.UTF_8), URLDecoder.decode(kv.substring(e + 1), StandardCharsets.UTF_8));
        }
        return m;
    }

    static void asset(HttpExchange x, String name, String type) throws IOException {
        try (InputStream in = Server.class.getResourceAsStream("/static/" + name)) {
            if (in == null) send(x, 404, "text/plain", "missing asset");
            else send(x, 200, type, new String(in.readAllBytes(), StandardCharsets.UTF_8));
        }
    }

    static void send(HttpExchange x, int code, String type, String body) throws IOException {
        byte[] b = body.getBytes(StandardCharsets.UTF_8);
        x.getResponseHeaders().set("Content-Type", type);
        x.sendResponseHeaders(code, b.length);
        x.getResponseBody().write(b);
        x.close();
    }
}
