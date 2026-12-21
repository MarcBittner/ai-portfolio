package lab;

import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.io.InputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.Random;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.Executors;
import java.util.concurrent.Semaphore;
import java.util.concurrent.atomic.LongAdder;

public final class Server {
    private static final Engine engine = new Engine(secret(), System::nanoTime);
    private static final Semaphore heavy = new Semaphore(1);
    private static final long[] BUCKET_MICROS = {50, 100, 250, 500, 1000, 2500, 5000, 10000, 50000};
    private static final LongAdder[] hist = new LongAdder[BUCKET_MICROS.length + 1];
    private static final ConcurrentHashMap<Integer, LongAdder> byStatus = new ConcurrentHashMap<>();

    static {
        for (int i = 0; i < hist.length; i++) hist[i] = new LongAdder();
    }

    private static byte[] secret() {
        String s = System.getenv("TOKEN_SECRET");
        return (s == null || s.isBlank() ? "demo-only-secret" : s).getBytes(StandardCharsets.UTF_8);
    }

    public static void main(String[] args) throws Exception {
        int port = Integer.parseInt(System.getenv().getOrDefault("PORT", "8080"));
        HttpServer srv = HttpServer.create(new InetSocketAddress(port), 256);
        srv.setExecutor(Executors.newVirtualThreadPerTaskExecutor());
        srv.createContext("/", Server::handle);
        Thread feed = new Thread(Server::feed, "feed");
        feed.setDaemon(true);
        feed.start();
        srv.start();
    }

    private static void feed() {
        Random rnd = new Random(42);
        while (true) {
            try {
                Thread.sleep(1500);
            } catch (InterruptedException e) {
                return;
            }
            Engine.Market m = engine.markets[rnd.nextInt(engine.markets.length)];
            int sel = rnd.nextInt(m.selections().length);
            int cur = engine.snapshot(m.id()).prices()[sel];
            engine.tick(m.id(), sel, cur + (rnd.nextInt(5) - 2) * 10);
        }
    }

    private static void handle(HttpExchange x) throws IOException {
        long t0 = System.nanoTime();
        int status = 500;
        try {
            status = route(x);
        } catch (IllegalArgumentException e) {
            status = send(x, 400, "{\"error\":" + Json.esc(String.valueOf(e.getMessage())) + "}");
        } catch (Exception e) {
            status = send(x, 500, "{\"error\":\"internal\"}");
        } finally {
            record((System.nanoTime() - t0) / 1000, status);
            x.close();
        }
    }

    static void record(long micros, int status) {
        int b = 0;
        while (b < BUCKET_MICROS.length && micros > BUCKET_MICROS[b]) b++;
        hist[b].increment();
        byStatus.computeIfAbsent(status, k -> new LongAdder()).increment();
    }

    private static int route(HttpExchange x) throws IOException {
        String path = x.getRequestURI().getPath();
        String method = x.getRequestMethod();
        Map<String, String> q = query(x.getRequestURI().getRawQuery());
        switch (method + " " + path) {
            case "GET /" -> {
                try (InputStream in = Server.class.getResourceAsStream("/index.html")) {
                    return sendBytes(x, 200, "text/html; charset=utf-8", in.readAllBytes());
                }
            }
            case "GET /health" -> { return send(x, 200, "{\"ok\":true}"); }
            case "GET /api/odds" -> { return send(x, 200, odds()); }
            case "POST /api/token" -> {
                int a = intArg(q, "account");
                if (a < 0 || a >= Engine.ACCOUNTS) throw new IllegalArgumentException("account out of range");
                return send(x, 200, "{\"account\":" + a + ",\"token\":\"" + engine.token(a) + "\",\"balance\":" + engine.balanceOf(a) + "}");
            }
            case "POST /api/wagers" -> { return wager(x); }
            case "GET /api/account" -> {
                int a = intArg(q, "id");
                if (a < 0 || a >= Engine.ACCOUNTS) throw new IllegalArgumentException("account out of range");
                return send(x, 200, "{\"account\":" + a + ",\"balance\":" + engine.balanceOf(a) + "}");
            }
            case "GET /api/invariants" -> {
                Engine.Invariant i = engine.invariant();
                return send(x, 200, "{\"balances\":" + i.balances() + ",\"stakes\":" + i.stakes() + ",\"expected\":" + i.expected()
                    + ",\"holds\":" + i.holds() + ",\"accepted\":" + i.accepted() + "}");
            }
            case "GET /api/metrics" -> { return send(x, 200, metrics()); }
            case "GET /api/design" -> { return send(x, 200, Design.json()); }
            case "POST /api/load" -> { return load(x, q); }
            case "POST /api/burst" -> { return send(x, 200, burstJson()); }
            case "POST /api/storm" -> { return send(x, 200, stormJson(Math.min(Math.max(intArg(q, "n"), 2), 500))); }
            default -> { return send(x, 404, "{\"error\":\"not found\"}"); }
        }
    }

    private static int wager(HttpExchange x) throws IOException {
        String body = new String(x.getRequestBody().readNBytes(4096), StandardCharsets.UTF_8);
        Map<String, String> m = Json.parseFlat(body);
        Engine.Wager w;
        try {
            w = new Engine.Wager(m.get("key"), Integer.parseInt(m.get("account")), m.get("market"), Integer.parseInt(m.get("selection")),
                Long.parseLong(m.get("stake")), Integer.parseInt(m.get("price")));
        } catch (NumberFormatException e) {
            throw new IllegalArgumentException("numeric field expected");
        }
        Engine.Result r = engine.place(x.getRequestHeaders().getFirst("X-Token"), w);
        return send(x, r.status(), "{\"code\":\"" + r.code() + "\",\"wagerId\":" + (r.wagerId() == null ? "null" : Json.esc(r.wagerId()))
            + ",\"currentPrice\":" + r.currentPrice() + ",\"balance\":" + r.balance() + "}");
    }

    private static String odds() {
        StringBuilder b = new StringBuilder("[");
        for (int i = 0; i < engine.markets.length; i++) {
            Engine.Market m = engine.markets[i];
            Engine.Snapshot s = engine.snapshot(m.id());
            if (i > 0) b.append(',');
            b.append("{\"id\":").append(Json.esc(m.id())).append(",\"name\":").append(Json.esc(m.name())).append(",\"version\":")
                .append(s.version()).append(",\"selections\":[");
            for (int j = 0; j < m.selections().length; j++) {
                if (j > 0) b.append(',');
                b.append("{\"name\":").append(Json.esc(m.selections()[j])).append(",\"price\":").append(s.prices()[j]).append('}');
            }
            b.append("]}");
        }
        return b.append(']').toString();
    }

    private static String metrics() {
        long total = 0;
        for (LongAdder a : hist) total += a.sum();
        long p50 = pct(total, 0.50), p99 = pct(total, 0.99);
        StringBuilder st = new StringBuilder();
        for (var en : new java.util.TreeMap<>(byStatus).entrySet()) {
            if (st.length() > 0) st.append(',');
            st.append('"').append(en.getKey()).append("\":").append(en.getValue().sum());
        }
        return "{\"requests\":" + total + ",\"p50MicrosUpTo\":" + p50 + ",\"p99MicrosUpTo\":" + p99 + ",\"byStatus\":{" + st + "},\"accepted\":"
            + engine.accepted.sum() + ",\"rejected\":" + engine.rejected.sum() + ",\"replays\":" + engine.replays.sum() + "}";
    }

    private static long pct(long total, double p) {
        if (total == 0) return 0;
        long need = (long) Math.ceil(total * p), seen = 0;
        for (int i = 0; i < hist.length; i++) {
            seen += hist[i].sum();
            if (seen >= need) return i < BUCKET_MICROS.length ? BUCKET_MICROS[i] : -1;
        }
        return -1;
    }

    private static int load(HttpExchange x, Map<String, String> q) throws IOException {
        int n = Math.min(Math.max(intArg(q, "n"), 1000), 100_000);
        int threads = Math.min(Math.max(intArg(q, "threads"), 1), 16);
        if (!heavy.tryAcquire()) return send(x, 429, "{\"error\":\"a load run is already in progress\"}");
        try {
            Load.Run a = Load.run("striped", n, threads);
            Load.Run b = Load.run("global-lock", n, threads);
            return send(x, 200, "{\"budgetP99Micros\":" + Load.P99_BUDGET_MICROS + ",\"runs\":[" + runJson(a) + "," + runJson(b)
                + "],\"releaseBar\":" + (a.passes() ? "\"PASS\"" : "\"FAIL\"") + "}");
        } finally {
            heavy.release();
        }
    }

    static String runJson(Load.Run r) {
        return "{\"mode\":\"" + r.mode() + "\",\"requests\":" + r.n() + ",\"threads\":" + r.threads() + ",\"seconds\":" + String.format("%.3f", r.seconds())
            + ",\"perSec\":" + Math.round(r.perSec()) + ",\"p50Micros\":" + r.p50Micros() + ",\"p99Micros\":" + r.p99Micros()
            + ",\"accepted\":" + r.accepted() + ",\"expectedAccepted\":" + r.expectedAccepted() + ",\"replays\":" + r.replays()
            + ",\"expectedReplays\":" + r.expectedReplays() + ",\"staleRejected\":" + r.staleRejected() + ",\"expectedStale\":" + r.expectedStale()
            + ",\"moneyConserved\":" + r.moneyConserved() + ",\"outcomesMatch\":" + r.outcomesMatch() + "}";
    }

    private static String burstJson() {
        Load.Burst b = Load.burst();
        return "{\"sent\":" + b.sent() + ",\"ok\":" + b.ok() + ",\"limited\":" + b.limited() + ",\"okAfterOneSecond\":" + b.okAfterOneSecond() + "}";
    }

    private static String stormJson(int n) {
        Load.Storm s = Load.storm(n);
        return "{\"submissions\":" + s.submissions() + ",\"accepted\":" + s.accepted() + ",\"replays\":" + s.replays() + ",\"debitedCents\":"
            + s.debited() + ",\"singleDebit\":" + s.singleDebit() + "}";
    }

    private static int intArg(Map<String, String> q, String k) {
        try {
            return Integer.parseInt(q.getOrDefault(k, "0"));
        } catch (NumberFormatException e) {
            throw new IllegalArgumentException(k + " must be a number");
        }
    }

    static Map<String, String> query(String raw) {
        Map<String, String> m = new java.util.HashMap<>();
        if (raw == null) return m;
        for (String kv : raw.split("&")) {
            int i = kv.indexOf('=');
            if (i > 0) m.put(java.net.URLDecoder.decode(kv.substring(0, i), StandardCharsets.UTF_8), java.net.URLDecoder.decode(kv.substring(i + 1), StandardCharsets.UTF_8));
        }
        return m;
    }

    private static int send(HttpExchange x, int status, String json) throws IOException {
        return sendBytes(x, status, "application/json", json.getBytes(StandardCharsets.UTF_8));
    }

    private static int sendBytes(HttpExchange x, int status, String type, byte[] b) throws IOException {
        x.getResponseHeaders().set("Content-Type", type);
        x.getResponseHeaders().set("Cache-Control", "no-store");
        x.sendResponseHeaders(status, b.length);
        x.getResponseBody().write(b);
        return status;
    }
}
