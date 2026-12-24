package outagereview;

import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.io.InputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Map;
import java.util.concurrent.Executors;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;
import java.util.function.Function;

/** The HTTP side. It keeps no state: every request brings its files and facts, so visitors cannot disturb each other. */
public final class Main {
    record ReviewRequest(Files3 files, Facts facts, List<Fix> fixes) {}

    record PlanRequest(Files3 files, Facts facts, Costs costs) {}

    record RecordRequest(String program, Files3 files, Facts facts, Costs costs, List<Fix> fixes) {}

    record FixChange(Fix fix, String change) {}

    record ReviewReply(Review review, Files3 files, String diff, List<FixChange> applied, List<FixChange> available) {}

    record FixInfo(Fix id, String title, Fix.Team team) {}

    record Start(List<Samples> samples, List<FixInfo> fixes, Costs costs) {}

    record Problem(String error, String file, Integer line) {}

    record Reply(int status, String type, byte[] body) {}

    private static final int MAX_BODY = 400_000;
    private static final long PLAN_BUDGET_MS = 20_000;
    private static final Map<String, String> TYPES = Map.of("html", "text/html; charset=utf-8", "js", "text/javascript; charset=utf-8",
            "css", "text/css; charset=utf-8", "svg", "image/svg+xml");

    /** The simulation is pure CPU work, so one runs at a time. A long search has its own line and never blocks a review. */
    private final Semaphore reviews = new Semaphore(1, true);
    private final Semaphore searches = new Semaphore(1, true);
    private final HttpServer server;

    Main(int port) throws IOException {
        server = HttpServer.create(new InetSocketAddress(port), 64);
        server.setExecutor(Executors.newVirtualThreadPerTaskExecutor());
        server.createContext("/", this::handle);
        server.start();
    }

    public static void main(String[] args) throws IOException {
        // Slow clients must not hold a connection for ever.
        System.setProperty("sun.net.httpserver.maxReqTime", "30");
        System.setProperty("sun.net.httpserver.maxRspTime", "60");
        Main main = new Main(Integer.parseInt(System.getenv().getOrDefault("PORT", "8080")));
        Runtime.getRuntime().addShutdownHook(new Thread(main::stop));
        System.out.println("Listening on " + main.port());
    }

    int port() { return server.getAddress().getPort(); }

    void stop() { server.stop(0); }

    private void handle(HttpExchange x) throws IOException {
        Reply reply;
        try {
            reply = route(x);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            reply = problem(503, "The service is stopping.", null, null);
        } catch (RuntimeException | StackOverflowError e) {
            reply = failure(e);
        }
        try (x) {
            x.getResponseHeaders().set("Content-Type", reply.type);
            x.getResponseHeaders().set("X-Content-Type-Options", "nosniff");
            if (x.getResponseHeaders().getFirst("Cache-Control") == null) x.getResponseHeaders().set("Cache-Control", "no-store");
            boolean head = x.getRequestMethod().equals("HEAD");
            x.sendResponseHeaders(reply.status, head || reply.body.length == 0 ? -1 : reply.body.length);
            if (!head && reply.body.length > 0) x.getResponseBody().write(reply.body);
        }
    }

    static Reply failure(Throwable e) {
        if (e instanceof UnreadableException u) return problem(422, u.getMessage(), u.file(), u.line());
        if (e instanceof Json.BadJson || e instanceof IllegalArgumentException) return problem(422, e.getMessage(), null, null);
        if (e instanceof StackOverflowError) return problem(422, "A value in these files is too long to read.", null, null);
        e.printStackTrace();
        return problem(500, "The review stopped on an error of its own. Your files were not kept.", null, null);
    }

    private Reply route(HttpExchange x) throws IOException, InterruptedException {
        String path = x.getRequestURI().getPath();
        boolean get = x.getRequestMethod().equals("GET") || x.getRequestMethod().equals("HEAD");
        return switch (path) {
            case "/health" -> json(Map.of("status", "ok"));
            case "/api/start" -> get ? json(start()) : problem(405, "Use GET.", null, null);
            case "/api/review" -> compute(x, reviews, ReviewRequest.class, Main::review);
            case "/api/plan" -> compute(x, searches, PlanRequest.class, r -> {
                check(r.files, r.facts);
                checkCosts(r.costs);
                return Planner.plan(r.files, r.facts, r.costs, PLAN_BUDGET_MS);
            });
            case "/api/record" -> compute(x, reviews, RecordRequest.class, r -> {
                check(r.files, r.facts);
                checkCosts(r.costs);
                return Map.of("markdown", DecisionRecord.of(r.program, r.files, r.facts, r.costs, fixes(r.fixes)));
            });
            default -> get && !path.startsWith("/api/") ? page(x, path) : problem(404, "Nothing here.", null, null);
        };
    }

    private <T> Reply compute(HttpExchange x, Semaphore turn, Class<T> type, Function<T, Object> work) throws IOException, InterruptedException {
        if (!x.getRequestMethod().equals("POST")) return problem(405, "Use POST.", null, null);
        byte[] body = x.getRequestBody().readNBytes(MAX_BODY + 1);
        if (body.length > MAX_BODY) {
            // Read on for a while: a client that is still sending would see a broken connection, not the answer.
            x.getRequestBody().readNBytes(10 * MAX_BODY);
            return problem(413, "The request is too large. Each file may have 60,000 characters.", null, null);
        }
        T request = Json.read(new String(body, StandardCharsets.UTF_8), type);
        if (request == null) throw new Json.BadJson("The body is empty");
        if (!turn.tryAcquire(20, TimeUnit.SECONDS)) {
            return problem(429, "Other reviews are running. Try again in a few seconds.", null, null);
        }
        try {
            return json(work.apply(request));
        } finally {
            turn.release();
        }
    }

    private static ReviewReply review(ReviewRequest r) {
        check(r.files, r.facts);
        List<FixChange> applied = new ArrayList<>();
        Files3 now = r.files;
        List<Fix> wanted = fixes(r.fixes);
        for (Fix fix : Fix.values()) {
            if (!wanted.contains(fix)) continue;
            var change = fix.apply(now, r.facts);
            if (change.isEmpty()) continue;
            now = change.get().files();
            applied.add(new FixChange(fix, change.get().summary()));
        }
        List<FixChange> available = Arrays.stream(Fix.values())
                .flatMap(fix -> fix.apply(r.files, r.facts).stream().map(change -> new FixChange(fix, change.summary()))).toList();
        return new ReviewReply(Review.of(DesignReader.read(now), r.facts), now, Diff.of(r.files, now), applied, available);
    }

    private static void check(Files3 files, Facts facts) {
        if (files == null || facts == null) throw new IllegalArgumentException("Files and facts are both needed.");
        files.check();
        facts.check();
    }

    private static void checkCosts(Costs costs) {
        if (costs == null) throw new IllegalArgumentException("Costs are needed.");
        costs.check();
    }

    private static List<Fix> fixes(List<Fix> asked) { return asked == null ? List.of() : asked; }

    private static Start start() {
        return new Start(Samples.all(), Arrays.stream(Fix.values()).map(f -> new FixInfo(f, f.title, f.team)).toList(), Costs.defaults());
    }

    private static Reply page(HttpExchange x, String path) throws IOException {
        String file = path.equals("/") ? "/index.html" : path;
        String type = TYPES.get(file.substring(file.lastIndexOf('.') + 1));
        if (type == null || file.contains("..")) return problem(404, "Nothing here.", null, null);
        try (InputStream in = Main.class.getResourceAsStream("/static" + file)) {
            if (in == null) return problem(404, "Nothing here.", null, null);
            // Vite puts a content hash in these names.
            if (file.startsWith("/assets/")) x.getResponseHeaders().set("Cache-Control", "public, max-age=31536000, immutable");
            return new Reply(200, type, in.readAllBytes());
        }
    }

    private static Reply json(Object o) { return new Reply(200, "application/json", Json.write(o).getBytes(StandardCharsets.UTF_8)); }

    /** A message may quote a pasted name, and that can be as long as the file. */
    static String brief(String message) { return message.length() <= 300 ? message : message.substring(0, 200) + " ... " + message.substring(message.length() - 80); }

    private static Reply problem(int status, String message, String file, Integer line) {
        return new Reply(status, "application/json", Json.write(new Problem(brief(message), file, line)).getBytes(StandardCharsets.UTF_8));
    }
}
