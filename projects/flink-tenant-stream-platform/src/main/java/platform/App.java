package platform;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.atomic.AtomicInteger;

public final class App {
    static final int EVENTS = 3000;
    private static final ObjectMapper JSON = new ObjectMapper();
    private static final ExecutorService WORKER = Executors.newSingleThreadExecutor();
    private static final AtomicInteger DRILLS = new AtomicInteger();
    private static final Map<String, Map<String, Object>> LAST = new ConcurrentHashMap<>();
    private static final Map<String, CompletableFuture<Map<String, Object>>> CACHE = new ConcurrentHashMap<>();

    record DrillRequest(String tenant, Integer boundSec, Integer checkpointMs, Integer crashAt) {}

    public static void main(String[] args) throws IOException {
        int port = Integer.parseInt(System.getenv().getOrDefault("PORT", "8080"));
        start(port);
        submit(new DrillRequest(Tenant.ALL.get(0).id(), null, null, null));
        System.out.println("listening on " + port);
    }

    static HttpServer start(int port) throws IOException {
        HttpServer server = HttpServer.create(new InetSocketAddress(port), 0);
        server.setExecutor(Executors.newFixedThreadPool(4));
        server.createContext("/", App::handle);
        server.start();
        return server;
    }

    private static void handle(HttpExchange x) throws IOException {
        String path = x.getRequestURI().getPath();
        String method = x.getRequestMethod();
        try {
            if (path.equals("/health")) {
                json(x, 200, Map.of("status", "ok"));
            } else if (path.equals("/") && method.equals("GET")) {
                try (var in = App.class.getResourceAsStream("/index.html")) {
                    send(x, 200, "text/html; charset=utf-8", in.readAllBytes());
                }
            } else if (path.equals("/metrics")) {
                send(x, 200, "text/plain; version=0.0.4", metrics().getBytes(StandardCharsets.UTF_8));
            } else if (path.equals("/api/tenants")) {
                json(x, 200, Tenant.ALL);
            } else if (path.equals("/api/drill") && method.equals("POST")) {
                CompletableFuture<Map<String, Object>> job = submit(read(x, DrillRequest.class));
                if (job == null) {
                    json(x, 429, Map.of("error", "the queue is full, try again in a minute"));
                } else if (!job.isDone()) {
                    json(x, 202, Map.of("state", "running"));
                } else {
                    json(x, 200, job.join());
                }
            } else if (path.equals("/api/onboard") && method.equals("POST")) {
                json(x, 200, Onboarding.review(read(x, Onboarding.Request.class)));
            } else {
                json(x, 404, Map.of("error", "not found"));
            }
        } catch (IllegalArgumentException | com.fasterxml.jackson.core.JacksonException e) {
            json(x, 400, Map.of("error", e.getMessage()));
        } catch (Exception e) {
            e.printStackTrace();
            json(x, 500, Map.of("error", "run failed"));
        } finally {
            x.close();
        }
    }

    /** Jobs run one at a time in the background: a proxy would cut a request held open for a whole drill. */
    static synchronized CompletableFuture<Map<String, Object>> submit(DrillRequest r) {
        Tenant tenant = Tenant.byId(r.tenant());
        int bound = range("boundSec", r.boundSec(), 5, 0, 40);
        int checkpoint = range("checkpointMs", r.checkpointMs(), 100, 50, 500);
        int crashAt = range("crashAt", r.crashAt(), 1500, 500, EVENTS - 500);
        String key = tenant.id() + ":" + bound + ":" + checkpoint + ":" + crashAt;
        CompletableFuture<Map<String, Object>> job = CACHE.get(key);
        if (job != null && job.isCompletedExceptionally()) {
            CACHE.remove(key);
            throw new IllegalStateException("drill failed");
        }
        if (job != null) {
            return job;
        }
        if (CACHE.values().stream().filter(j -> !j.isDone()).count() >= 5) {
            return null;
        }
        if (CACHE.size() > 200) {
            CACHE.values().removeIf(CompletableFuture::isDone);
        }
        job = CompletableFuture.supplyAsync(() -> {
            try {
                Map<String, Object> result = TenantJob.drill(tenant, EVENTS, bound, checkpoint, crashAt);
                DRILLS.incrementAndGet();
                LAST.put(tenant.id(), result);
                return result;
            } catch (Exception e) {
                e.printStackTrace();
                throw new CompletionException(e);
            }
        }, WORKER);
        CACHE.put(key, job);
        return job;
    }

    private static int range(String name, Integer value, int fallback, int min, int max) {
        int v = value == null ? fallback : value;
        if (v < min || v > max) {
            throw new IllegalArgumentException(name + " must be " + min + " to " + max);
        }
        return v;
    }

    private static String metrics() {
        StringBuilder s = new StringBuilder("# TYPE platform_drills_total counter\nplatform_drills_total " + DRILLS.get() + "\n");
        LAST.forEach((tenant, r) -> {
            for (String name : new String[] {"checkpointsCompleted", "replayedEvents", "recoveryMs", "lateEvents"}) {
                String metric = "platform_job_" + name.replaceAll("([A-Z])", "_$1").toLowerCase();
                s.append(metric).append("{tenant=\"").append(tenant).append("\"} ").append(r.get(name)).append('\n');
            }
        });
        return s.toString();
    }

    private static <T> T read(HttpExchange x, Class<T> type) throws IOException {
        byte[] body = x.getRequestBody().readNBytes(4096);
        return JSON.readValue(body, type);
    }

    private static void json(HttpExchange x, int status, Object value) throws IOException {
        send(x, status, "application/json", JSON.writeValueAsBytes(value));
    }

    private static void send(HttpExchange x, int status, String type, byte[] body) throws IOException {
        x.getResponseHeaders().set("Content-Type", type);
        x.sendResponseHeaders(status, body.length);
        x.getResponseBody().write(body);
    }
}
