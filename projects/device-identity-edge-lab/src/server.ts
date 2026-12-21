import { createServer, type IncomingMessage, type ServerResponse } from "node:http";
import { readFileSync } from "node:fs";
import { randomBytes } from "node:crypto";
import { stripTypeScriptTypes } from "node:module";
import { EDGE_PLATFORMS, customerToken, edgeConfig, identify, isCustomerId, routeFor, type EdgePlatform } from "./edge.ts";
import { BROWSERS, MODES, SCENARIOS, scenarioRules } from "./policy.ts";
import { regressions, simulate, type Cell } from "./sim.ts";
import { PAGE } from "./ui.ts";

const SECRET = process.env.EDGE_SECRET ?? "demo-edge-secret";
const DEMO_CUSTOMER = "demo-site";
const SDK_JS = stripTypeScriptTypes(readFileSync(new URL("./sdk.ts", import.meta.url), "utf8"));
const events: Array<{ at: string; id: string; type: string }> = [];
const cache = new Map<string, Cell[]>();

function cells(scenario: string): Cell[] | null {
  const hit = cache.get(scenario);
  if (hit) return hit;
  const rules = scenarioRules(scenario);
  if (!rules) return null;
  const out = simulate(rules);
  cache.set(scenario, out);
  return out;
}

function send(res: ServerResponse, status: number, body: unknown, type = "application/json", extra: Record<string, string> = {}) {
  res.writeHead(status, { "content-type": type, "cache-control": "no-store", ...extra });
  res.end(typeof body === "string" ? body : JSON.stringify(body));
}

export function handle(req: IncomingMessage, res: ServerResponse) {
  const url = new URL(req.url ?? "/", "http://x");
  const p = url.pathname;
  if (p === "/health") return send(res, 200, { ok: true });
  if (p === "/") return send(res, 200, PAGE, "text/html; charset=utf-8");

  if (p === "/api/scenarios") return send(res, 200, { scenarios: SCENARIOS.map(({ id, title }) => ({ id, title })) });
  if (p === "/api/simulate") {
    const c = cells(url.searchParams.get("scenario") ?? "baseline");
    return c ? send(res, 200, { cells: c, browsers: BROWSERS, modes: MODES }) : send(res, 404, { error: "unknown scenario" });
  }
  if (p === "/api/alerts") {
    const s = url.searchParams.get("scenario") ?? "";
    const cur = cells(s);
    const base = cells("baseline");
    return cur && base ? send(res, 200, { scenario: s, alerts: regressions(base, cur) }) : send(res, 404, { error: "unknown scenario" });
  }
  if (p === "/api/edge/path") {
    const c = url.searchParams.get("customer") ?? "";
    return isCustomerId(c) ? send(res, 200, { path: `/p/${customerToken(c, SECRET)}` }) : send(res, 400, { error: "bad customer id" });
  }
  if (p === "/api/edge/config") {
    const c = url.searchParams.get("customer") ?? "";
    const pl = url.searchParams.get("platform") ?? "";
    if (!isCustomerId(c)) return send(res, 400, { error: "customer id: 2-41 chars, lowercase letters, digits, dashes" });
    if (!(EDGE_PLATFORMS as readonly string[]).includes(pl)) return send(res, 400, { error: "unknown platform" });
    return send(res, 200, { path: `/p/${customerToken(c, SECRET)}`, config: edgeConfig(pl as EdgePlatform, c, SECRET) });
  }
  if (p === "/api/events") return send(res, 200, { events: events.slice(-20) });

  const route = routeFor(p, DEMO_CUSTOMER, SECRET);
  if (route?.kind === "sdk") return send(res, 200, SDK_JS, "text/javascript; charset=utf-8");
  if (route?.kind === "identify") {
    const mode = url.searchParams.get("mode") === "chips" ? "chips" : "first-party";
    const r = identify(req.headers.cookie, url.searchParams.get("hint"), mode, () => "did_" + randomBytes(10).toString("hex"));
    return send(res, 200, { id: r.id, isNew: r.isNew }, "application/json", { "set-cookie": r.setCookie });
  }
  if (route?.kind === "event") {
    events.push({ at: new Date().toISOString(), id: url.searchParams.get("id") ?? "", type: url.searchParams.get("type") ?? "" });
    if (events.length > 200) events.shift();
    return send(res, 204, "");
  }
  send(res, 404, { error: "not found" });
}

if (process.argv[1] === new URL(import.meta.url).pathname) {
  const port = Number(process.env.PORT ?? 8080);
  createServer(handle).listen(port, () => console.log(`device-identity-edge-lab on :${port}`));
}
