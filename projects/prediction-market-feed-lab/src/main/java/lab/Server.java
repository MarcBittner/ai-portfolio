package lab;

import com.sun.net.httpserver.*;
import java.io.*;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.*;
import java.util.concurrent.*;

import lab.Model.*;

public final class Server {
    static final int TICKS = 240;

    record Prepared(long seed, FeedGen.Feed feed, Monitor.Run run, Backtest.Result unguarded, Backtest.Result guarded) {}

    static final Map<Long, Prepared> CACHE = new ConcurrentHashMap<>();
    static final Map<Integer, Map<String, Object>> PENDING = new ConcurrentHashMap<>();
    static final List<Map<String, Object>> AUDIT = Collections.synchronizedList(new ArrayList<>());
    static int pendingSeq = 0;
    static final String GATEWAY = System.getenv("LLM_GATEWAY_URL");

    static Prepared prepare(long seed) {
        return CACHE.computeIfAbsent(seed, s -> {
            if (CACHE.size() > 8) CACHE.clear();
            var feed = FeedGen.generate(s, TICKS);
            var run = Monitor.run(feed.lines());
            var un = Backtest.run(run.books(), Set.of(), false, false);
            var gu = Backtest.run(run.books(), run.suspect(), false, false);
            return new Prepared(s, feed, run, un, gu);
        });
    }

    public static void main(String[] args) throws Exception {
        int port = Integer.parseInt(System.getenv().getOrDefault("PORT", "8080"));
        HttpServer srv = HttpServer.create(new InetSocketAddress(port), 0);
        srv.setExecutor(Executors.newFixedThreadPool(6));
        srv.createContext("/", Server::route);
        srv.start();
        System.out.println("listening on " + port);
    }

    static void route(HttpExchange x) throws IOException {
        try {
            String path = x.getRequestURI().getPath();
            Map<String, String> q = query(x.getRequestURI().getRawQuery());
            long seed = Long.parseLong(q.getOrDefault("seed", "7"));
            switch (path) {
                case "/health" -> send(x, 200, "application/json", Json.write(Json.m("status", "ok")));
                case "/" -> send(x, 200, "text/html; charset=utf-8", resource("/index.html"));
                case "/api/run" -> send(x, 200, "application/json", Json.write(runView(prepare(seed))));
                case "/api/eval" -> send(x, 200, "application/json", Json.write(evalView(prepare(seed))));
                case "/api/bench" -> send(x, 200, "application/json", Json.write(bench(Math.min(6000, Integer.parseInt(q.getOrDefault("ticks", "4000"))))));
                case "/api/eval-model" -> send(x, 200, "application/json", Json.write(evalModel(visitor(x))));
                case "/api/audit" -> send(x, 200, "application/json", Json.write(Json.m("audit", new ArrayList<>(AUDIT), "pending", PENDING.values())));
                case "/api/triage" -> send(x, 200, "application/json", Json.write(triage(Json.obj(body(x)), visitor(x))));
                case "/api/decide" -> send(x, 200, "application/json", Json.write(decide(Json.obj(body(x)))));
                default -> send(x, 404, "application/json", Json.write(Json.m("error", "not found")));
            }
        } catch (IllegalArgumentException | IllegalStateException e) {
            send(x, 400, "application/json", Json.write(Json.m("error", String.valueOf(e.getMessage()))));
        } catch (Exception e) {
            send(x, 500, "application/json", Json.write(Json.m("error", e.toString())));
        }
    }

    static Object runView(Prepared p) {
        List<Object> alerts = new ArrayList<>();
        for (Alert a : p.run().alerts())
            alerts.add(Json.m("id", a.id(), "kind", a.kind(), "market", a.market(), "venue", a.venue(), "ts", a.ts(), "detail", a.detail(), "policy", Triage.policy(a.kind())));
        List<Object> samples = new ArrayList<>();
        Set<String> seenVenue = new HashSet<>();
        Map<String, Long> seq = new HashMap<>();
        Set<String> seenKind = new HashSet<>();
        Map<Integer, String> labelAt = new HashMap<>();
        for (Label l : p.feed().labels()) if (l.raw() >= 0 && l.market().equals(FeedGen.MARKETS[0])) labelAt.put(l.raw(), l.kind());
        for (int i = 0; i < p.feed().lines().size(); i++) {
            String line = p.feed().lines().get(i);
            Normalizer.Result r = Normalizer.normalize(line, i, seq);
            String venue = r.book() != null ? r.book().venue() : r.reject().venue();
            String why = labelAt.get(i);
            boolean pick = (r.book() != null && seenVenue.add(venue)) || (why != null && seenKind.add(why));
            if (!pick) continue;
            samples.add(Json.m("raw", line,
                    "canonical", r.book() != null ? Json.m("venue", r.book().venue(), "market", r.book().market(), "bid_pts", r.book().bidBp() / 100.0, "ask_pts", r.book().askBp() / 100.0, "size", r.book().size()) : null,
                    "reject", r.reject() != null ? r.reject().kind() + ": " + r.reject().detail() : null));
        }
        List<Object> trades = new ArrayList<>();
        for (var t : p.unguarded().trades().subList(0, Math.min(10, p.unguarded().trades().size())))
            trades.add(Json.m("market", t.market(), "buy", t.buy(), "sell", t.sell(), "gross_pts", t.grossBp() / 100.0, "size", t.size(), "pnl_usd", t.pnlBp() / 10000.0, "phantom", p.run().suspect().contains(t.raw())));
        int accepted = p.run().books().size();
        return Json.m("seed", p.seed(), "raw_events", p.run().rawCount(), "accepted", accepted, "rejects", p.run().rejectsByKind(),
                "alerts", alerts, "samples", samples, "trades", trades,
                "backtest", Json.m("unguarded_usd", p.unguarded().totalUsd(), "unguarded_trades", p.unguarded().trades().size(),
                        "guarded_usd", p.guarded().totalUsd(), "guarded_trades", p.guarded().trades().size(),
                        "phantom_usd", (p.unguarded().totalBp() - p.guarded().totalBp()) / 10000.0));
    }

    static Object evalView(Prepared p) {
        List<Object> rows = new ArrayList<>();
        for (Eval.Row r : Eval.detector(p.feed().labels(), p.run().alerts()))
            rows.add(Json.m("kind", r.kind(), "labelled", r.labelled(), "detected", r.detected(), "alerts", r.alerts(), "precision", r.precision(), "recall", r.recall()));
        boolean pass = Eval.detector(p.feed().labels(), p.run().alerts()).stream().allMatch(r -> r.recall() == 1.0 && r.precision() == 1.0);
        var naive = Backtest.run(p.run().books(), p.run().suspect(), true, false);
        var par = Backtest.run(p.run().books(), p.run().suspect(), false, true);
        Eval.PolicyScore ps = Eval.policyScore();
        return Json.m("detector", rows, "detector_gate", pass ? "PASS" : "FAIL",
                "backtest_equal", naive.totalBp() == par.totalBp() && naive.trades().equals(par.trades()),
                "backtest_total_usd", par.totalUsd(),
                "policy", Json.m("cases", ps.total(), "correct", ps.correct(), "context_cases", ps.contextTotal(), "context_correct", ps.contextCorrect()));
    }

    static Object bench(int ticks) {
        var feed = FeedGen.generate(11, ticks);
        var run = Monitor.run(feed.lines());
        Backtest.run(run.books(), run.suspect(), false, true);
        long t0 = System.nanoTime();
        var naive = Backtest.run(run.books(), run.suspect(), true, false);
        long t1 = System.nanoTime();
        var fast = Backtest.run(run.books(), run.suspect(), false, true);
        long t2 = System.nanoTime();
        double nMs = (t1 - t0) / 1e6, fMs = Math.max(0.01, (t2 - t1) / 1e6);
        int n = run.books().size();
        return Json.m("ticks", ticks, "events", n, "naive_ms", Math.round(nMs * 10) / 10.0, "indexed_parallel_ms", Math.round(fMs * 10) / 10.0,
                "speedup", Math.round(nMs / fMs * 10) / 10.0, "events_per_sec_indexed", Math.round(n / (fMs / 1000)),
                "results_identical", naive.totalBp() == fast.totalBp() && naive.trades().equals(fast.trades()), "pnl_usd", fast.totalUsd());
    }

    static Triage.Llm llm(String visitor) { return GATEWAY == null || GATEWAY.isBlank() ? null : Triage.gateway(GATEWAY, visitor); }

    static Object outcomeView(Triage.Outcome o) {
        return Json.m("policy", o.policy(), "model_proposed", o.proposed(), "final", o.finalAction(), "note", o.note(), "tier", o.tier(), "label", o.label(), "reason", o.reason());
    }

    static Object triage(Map<String, Object> req, String visitor) {
        Prepared p = prepare(((Number) req.getOrDefault("seed", 7.0)).longValue());
        int id = ((Number) req.get("alertId")).intValue();
        Alert a = p.run().alerts().stream().filter(x -> x.id() == id).findFirst().orElseThrow(() -> new IllegalArgumentException("no such alert"));
        Triage.Outcome o = Triage.triage(a, llm(visitor));
        Map<String, Object> view = (Map<String, Object>) outcomeView(o);
        synchronized (AUDIT) {
            if (o.finalAction().equals("HALT_MARKET")) {
                int pid = ++pendingSeq;
                PENDING.put(pid, Json.m("id", pid, "market", a.market(), "action", "HALT_MARKET", "alert", a.kind()));
                view.put("approval_id", pid);
                audit("proposed", "HALT_MARKET " + a.market() + " (" + a.kind() + ") awaiting human approval", o);
            } else {
                audit("auto-applied (simulated)", o.finalAction() + " " + a.market() + " (" + a.kind() + ")", o);
            }
        }
        return view;
    }

    static void audit(String what, String detail, Triage.Outcome o) {
        AUDIT.add(Json.m("n", AUDIT.size() + 1, "event", what, "detail", detail, "tier", o.tier()));
    }

    static Object decide(Map<String, Object> req) {
        int id = ((Number) req.get("id")).intValue();
        boolean approve = Boolean.TRUE.equals(req.get("approve"));
        Map<String, Object> pend = PENDING.remove(id);
        if (pend == null) throw new IllegalArgumentException("no pending approval " + id);
        AUDIT.add(Json.m("n", AUDIT.size() + 1, "event", approve ? "approved by human, halt applied (simulated)" : "rejected by human, no action",
                "detail", pend.get("action") + " " + pend.get("market"), "tier", "human"));
        return Json.m("ok", true, "applied", approve);
    }

    static Object evalModel(String visitor) {
        List<Object> rows = new ArrayList<>();
        int ok = 0, n = 0;
        Triage.Llm l = llm(visitor);
        for (Eval.Case c : Eval.CASES) {
            if (!c.context()) continue;
            Triage.Outcome o = Triage.triage(c.kind(), c.market(), c.venue(), c.detail(), l);
            boolean hit = o.finalAction().equals(c.expected());
            n++;
            if (hit) ok++;
            rows.add(Json.m("id", c.id(), "detail", c.kind() + ": " + c.detail(), "expected", c.expected(), "policy_only", Triage.policy(c.kind()),
                    "final", o.finalAction(), "hit", hit, "tier", o.tier(), "label", o.label(), "reason", o.reason()));
        }
        return Json.m("cases", rows, "correct", ok, "total", n);
    }

    static String visitor(HttpExchange x) {
        String f = x.getRequestHeaders().getFirst("X-Forwarded-For");
        return f != null ? f.split(",")[0].trim() : x.getRemoteAddress().getAddress().getHostAddress();
    }

    static Map<String, String> query(String raw) {
        Map<String, String> m = new HashMap<>();
        if (raw == null) return m;
        for (String kv : raw.split("&")) {
            int e = kv.indexOf('=');
            if (e > 0) m.put(kv.substring(0, e), java.net.URLDecoder.decode(kv.substring(e + 1), StandardCharsets.UTF_8));
        }
        return m;
    }

    static String body(HttpExchange x) throws IOException {
        return new String(x.getRequestBody().readNBytes(65536), StandardCharsets.UTF_8);
    }

    static String resource(String name) throws IOException {
        try (InputStream in = Server.class.getResourceAsStream(name)) {
            if (in == null) throw new IOException("missing resource " + name);
            return new String(in.readAllBytes(), StandardCharsets.UTF_8);
        }
    }

    static void send(HttpExchange x, int code, String type, String body) throws IOException {
        byte[] b = body.getBytes(StandardCharsets.UTF_8);
        x.getResponseHeaders().set("Content-Type", type);
        x.sendResponseHeaders(code, b.length);
        try (OutputStream o = x.getResponseBody()) { o.write(b); }
    }
}
