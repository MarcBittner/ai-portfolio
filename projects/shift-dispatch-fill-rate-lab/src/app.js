import { createServer } from "node:http";
import { makeMarket, runDispatch, sweepSeeds, review, STRATEGIES, GUARDRAILS } from "./sim.js";
import { createStore } from "./store.js";
import { PAGE } from "./ui.js";

const clamp = (v, lo, hi, d) => (Number.isFinite(+v) ? Math.min(hi, Math.max(lo, Math.round(+v * 100) / 100)) : d);

export function parseConfig(body = {}) {
  return {
    name: "candidate",
    waveSize: clamp(body.waveSize, 1, 10, 3),
    waves: clamp(body.waves, 1, 5, 3),
    reliabilityWeight: clamp(body.reliabilityWeight, 0, 1, 0.6),
    offerCap: clamp(body.offerCap, 1, 12, 4),
  };
}

export function createApp() {
  const store = createStore();
  const baseConfig = STRATEGIES.baseline;
  store.insert("production", { config: baseConfig, by: "initial", note: "nearest-6 broadcast" });

  function runExperiment(body) {
    const config = parseConfig(body);
    const seed = clamp(body.seed, 1, 9999, 7);
    const market = makeMarket({ seed });
    const base = runDispatch(market, baseConfig);
    const result = runDispatch(market, config);
    const sweep = sweepSeeds(config);
    const rv = review(result, sweep, base);
    return store.insert("experiments", { seed, config, baseline: base, result, sweep, review: rv });
  }

  function route(method, url, body) {
    const path = url.split("?")[0];
    if (method === "GET" && path === "/health") return [200, { ok: true }];
    if (method === "GET" && path === "/api/state")
      return [200, { production: store.live(), experiments: store.find("experiments").slice(0, 10), decisions: store.find("decisions").slice(0, 10), guardrails: GUARDRAILS.map((g) => ({ id: g.id, text: g.text })) }];
    if (method === "POST" && path === "/api/experiments") return [200, runExperiment(body)];
    if (method === "POST" && path === "/api/promote") {
      const exp = store.get("experiments", String(body.id));
      if (!exp) return [404, { error: "no such experiment" }];
      if (!exp.review.ready) {
        const failed = exp.review.checks.filter((c) => !c.pass).map((c) => c.text);
        store.insert("decisions", { experiment: exp._id, decision: "rejected", reason: failed });
        return [409, { error: "technical review failed", failed }];
      }
      const prod = store.insert("production", { config: exp.config, by: exp._id, note: `fill ${(exp.result.fillRate * 100).toFixed(1)}% vs ${(exp.baseline.fillRate * 100).toFixed(1)}% baseline` });
      store.insert("decisions", { experiment: exp._id, decision: "promoted", reason: [] });
      return [200, prod];
    }
    return [404, { error: "not found" }];
  }

  return createServer((req, res) => {
    if (req.method === "GET" && (req.url === "/" || req.url.startsWith("/?"))) {
      res.writeHead(200, { "content-type": "text/html; charset=utf-8" });
      return res.end(PAGE);
    }
    let raw = "";
    req.on("data", (c) => { raw += c; if (raw.length > 10000) req.destroy(); });
    req.on("end", () => {
      let body = {};
      try { body = raw ? JSON.parse(raw) : {}; } catch { res.writeHead(400); return res.end("{}"); }
      const [code, out] = route(req.method, req.url, body);
      res.writeHead(code, { "content-type": "application/json" });
      res.end(JSON.stringify(out));
    });
  });
}
