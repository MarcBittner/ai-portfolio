import { createServer, type IncomingMessage, type ServerResponse } from "node:http";
import { readFile } from "node:fs/promises";
import { extname, join, normalize } from "node:path";
import { performance } from "node:perf_hooks";
import { Ledger } from "../core/attribution.js";
import { offers, shoppers, type Offer, type Shopper } from "../core/catalog.js";
import { compare, decide, offline, seeded, simulate, type Arm } from "../core/experiment.js";
import { search, type Variant } from "../core/search.js";

export const PLANNED_PER_ARM = 4000;
export const BATCH = 1000;

const byId = (id: string): Offer => {
  const offer = offers.find((o) => o.id === id);
  if (!offer) throw new HttpError(404, "No such offer");
  return offer;
};

class HttpError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

const empty = (): Arm => ({ sessions: 0, clicks: 0, orders: 0, commission: 0 });
const add = (x: Arm, y: Arm): Arm => ({ sessions: x.sessions + y.sessions, clicks: x.clicks + y.clicks, orders: x.orders + y.orders, commission: x.commission + y.commission });

function freshState() {
  return { ledger: new Ledger(byId), arms: { A: empty(), B: empty() }, batches: 0, latencies: [] as number[] };
}

const p95 = (xs: number[]) => (xs.length ? [...xs].sort((a, b) => a - b)[Math.ceil(xs.length * 0.95) - 1] : 0);

export function createApp(webDir: string) {
  let state = freshState();

  function timed<T>(work: () => T): { result: T; ms: number } {
    const start = performance.now();
    const result = work();
    const ms = performance.now() - start;
    state.latencies.push(ms);
    if (state.latencies.length > 500) state.latencies.shift();
    return { result, ms };
  }

  function experiment() {
    const { A, B } = state.arms;
    const latency = p95(state.latencies);
    const clicks = A.sessions ? compare(A, B, "clicks") : null;
    const orders = A.sessions ? compare(A, B, "orders") : null;
    return {
      planned: PLANNED_PER_ARM, batch: BATCH, arms: state.arms, p95Ms: latency, clicks, orders,
      verdict: clicks && orders ? decide(clicks, orders, latency, A.sessions, PLANNED_PER_ARM) : null,
      offline: { A: offline("A"), B: offline("B") },
    };
  }

  async function api(method: string, url: URL, body: Record<string, unknown>): Promise<unknown> {
    const route = `${method} ${url.pathname}`;
    if (route === "GET /api/search") {
      const q = (url.searchParams.get("q") ?? "").slice(0, 80);
      const variant: Variant = url.searchParams.get("variant") === "A" ? "A" : "B";
      const shopper = shoppers.find((s) => s.id === url.searchParams.get("shopper"))?.id ?? ("guest" as Shopper["id"]);
      const { result, ms } = timed(() => search(q, shopper, variant));
      return { query: q, variant, tookMs: ms, hits: result };
    }
    if (route === "GET /api/experiment") return experiment();
    if (route === "POST /api/experiment/run") {
      if (state.arms.A.sessions < PLANNED_PER_ARM * 3) {
        const price = (id: string) => (byId(id).price * byId(id).commissionPct) / 100;
        for (const v of ["A", "B"] as const) {
          state.arms[v] = add(state.arms[v], simulate(v, BATCH, seeded(1000 + state.batches * 2 + (v === "B" ? 1 : 0)), price));
        }
        state.batches++;
      }
      return experiment();
    }
    if (route === "GET /api/ledger") return { clicks: state.ledger.clicks, outcomes: state.ledger.outcomes };
    if (route === "POST /api/click") {
      if (state.ledger.clicks.length >= 200) state.ledger = new Ledger(byId);
      return state.ledger.click(String(body.offerId), body.variant === "A" ? "A" : "B");
    }
    if (route === "POST /api/postback") {
      const click = state.ledger.clicks.find((c) => c.id === body.clickId);
      const orderId = String(body.orderId ?? `ord_${String(body.clickId)}`).slice(0, 40);
      const day = Number(body.day ?? 0);
      if (!Number.isFinite(day)) throw new HttpError(422, "day must be a number");
      if (state.ledger.outcomes.length >= 400) throw new HttpError(409, "The sample ledger is full. Press Reset sample data.");
      return state.ledger.postback({ orderId, clickId: String(body.clickId), amount: click ? byId(click.offerId).price : 0, day });
    }
    if (route === "POST /api/reset") {
      state = freshState();
      return { ok: true };
    }
    throw new HttpError(404, "Not found");
  }

  const types: Record<string, string> = { ".html": "text/html; charset=utf-8", ".js": "text/javascript", ".css": "text/css" };

  async function handle(req: IncomingMessage, res: ServerResponse) {
    const url = new URL(req.url ?? "/", "http://local");
    const json = (status: number, value: unknown) => {
      res.writeHead(status, { "content-type": "application/json" });
      res.end(JSON.stringify(value));
    };
    try {
      if (url.pathname === "/health") return json(200, { status: "ok", offers: offers.length });
      if (url.pathname.startsWith("/api/")) {
        let raw = "";
        for await (const chunk of req) {
          raw += chunk;
          if (raw.length > 4096) throw new HttpError(413, "Body too large");
        }
        let body: Record<string, unknown> = {};
        if (raw) {
          try {
            body = JSON.parse(raw) ?? {};
          } catch {
            throw new HttpError(400, "Body is not JSON");
          }
        }
        return json(200, await api(req.method ?? "GET", url, body));
      }
      const path = url.pathname === "/" ? "/index.html" : normalize(url.pathname);
      const file = await readFile(join(webDir, path)).catch(() => null);
      if (!file) return json(404, { error: "Not found" });
      res.writeHead(200, { "content-type": types[extname(path)] ?? "application/octet-stream" });
      res.end(file);
    } catch (error) {
      if (error instanceof HttpError) return json(error.status, { error: error.message });
      console.error(error);
      json(500, { error: "Something failed" });
    }
  }

  return createServer((req, res) => void handle(req, res));
}
