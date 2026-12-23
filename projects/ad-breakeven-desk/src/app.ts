import { createReadStream } from "node:fs";
import { createServer, type IncomingMessage, type ServerResponse } from "node:http";
import { join } from "node:path";
import { check } from "./check.ts";
import { cleanOffer, DEFAULT_OFFER, economics, FACTS, PRODUCT } from "./offer.ts";
import { judge, runDay, type Result } from "./test.ts";
import { ANGLE_LABEL, firstBatch, nextBatch, repair, type Ad } from "./write.ts";

const FILES: Record<string, string> = { "/": "index.html", "/app.js": "app.js", "/app.css": "app.css" };
const TYPES: Record<string, string> = { html: "text/html; charset=utf-8", js: "text/javascript; charset=utf-8", css: "text/css; charset=utf-8" };

class Bad extends Error {}

function json(res: ServerResponse, status: number, body: unknown) {
  res.writeHead(status, { "content-type": "application/json" }).end(JSON.stringify(body));
}

async function body(req: IncomingMessage): Promise<Record<string, unknown>> {
  let raw = "";
  for await (const chunk of req) {
    raw += chunk;
    if (raw.length > 200_000) throw new Bad("Request too large.");
  }
  try {
    const value = JSON.parse(raw || "{}");
    if (value && typeof value === "object") return value;
  } catch { /* falls through */ }
  throw new Bad("Request body must be a JSON object.");
}

// The server keeps no state, so visitors cannot see or change each other's test.
function ads(value: unknown): Ad[] {
  if (!Array.isArray(value) || value.length > 60) throw new Bad("Send up to 60 ads.");
  return value.map((a) => {
    if (!a || typeof a.id !== "string" || typeof a.headline !== "string" || typeof a.text !== "string" || !Object.hasOwn(ANGLE_LABEL, a.angle))
      throw new Bad("Each ad needs an id, an angle, a headline and text.");
    return { id: a.id, batch: Number(a.batch) || 1, angle: a.angle, headline: a.headline, text: a.text, problems: check(a.headline, a.text), repaired: !!a.repaired };
  });
}

function results(value: unknown): Result[] {
  if (!Array.isArray(value)) return [];
  return value.slice(0, 60).map((r) => {
    const n = (v: unknown) => (Number.isFinite(Number(v)) && Number(v) >= 0 ? Math.min(Number(v), 1e6) : 0);
    return { id: String(r?.id), spend: n(r?.spend), clicks: n(r?.clicks), orders: n(r?.orders), days: n(r?.days) };
  });
}

function score(list: Result[], offer: ReturnType<typeof cleanOffer>) {
  return Object.fromEntries(list.map((r) => [r.id, judge(r, offer)]));
}

async function api(path: string, req: IncomingMessage): Promise<unknown> {
  const input = await body(req);
  const offer = cleanOffer(input.offer);
  if (path === "/api/score") return { economics: economics(offer), verdicts: score(results(input.results), offer) };
  if (path === "/api/check") return { problems: check(String(input.headline ?? ""), String(input.text ?? "")) };
  const list = ads(input.ads);
  if (path === "/api/repair") {
    const taken = list.map((a) => a.headline);
    return { ads: list.map((a) => (a.problems.length ? repair(a, taken) : a)) };
  }
  if (path === "/api/day") {
    const prior = new Map(results(input.results).map((r) => [r.id, r]));
    for (const ad of list) {
      const r = prior.get(ad.id);
      if (ad.problems.length || (r && judge(r, offer).call === "Stop")) continue;
      prior.set(ad.id, runDay(ad, r));
    }
    const all = [...prior.values()];
    return { results: all, economics: economics(offer), verdicts: score(all, offer) };
  }
  if (path === "/api/next") {
    const verdicts = score(results(input.results), offer);
    const winners = list.filter((a) => verdicts[a.id]?.call === "Scale").map((a) => a.angle);
    const fresh = nextBatch(list, winners);
    return { ads: [...list, ...fresh], added: fresh.length };
  }
  return null;
}

export function createApp(publicDir: string) {
  return createServer(async (req, res) => {
    const path = (req.url ?? "/").split("?")[0];
    try {
      if (req.method === "GET") {
        if (path === "/health") return json(res, 200, { ok: true });
        if (path === "/api/start")
          return json(res, 200, { product: PRODUCT, facts: FACTS, offer: DEFAULT_OFFER, economics: economics(DEFAULT_OFFER), angles: ANGLE_LABEL, ads: firstBatch() });
        const file = FILES[path];
        if (file) {
          res.writeHead(200, { "content-type": TYPES[file.split(".")[1]] });
          return createReadStream(join(publicDir, file)).on("error", () => res.end()).pipe(res);
        }
      }
      if (req.method === "POST" && path.startsWith("/api/")) {
        const out = await api(path, req);
        if (out) return json(res, 200, out);
      }
      json(res, 404, { error: "Not found." });
    } catch (e) {
      if (e instanceof Bad) return json(res, 422, { error: e.message });
      console.error(e);
      json(res, 500, { error: "Something failed on the server." });
    }
  });
}
