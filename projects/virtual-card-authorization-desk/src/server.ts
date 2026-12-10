import { readFileSync } from "node:fs";
import { createServer, type IncomingMessage, type ServerResponse } from "node:http";
import { Authorizer, CARDS } from "./engine.ts";
import { evaluate } from "./evaluate.ts";
import { explain, type Explanation } from "./explain.ts";
import { runScenario, SCENARIOS } from "./scenarios.ts";
import { CHANGES, releaseCheck, reliability } from "./traffic.ts";

const page = readFileSync(new URL("../public/index.html", import.meta.url));

class TooLarge extends Error {}

export async function createApp() {
  const report = await evaluate();
  const panel = { on: await reliability(true), off: await reliability(false) };
  let live = new Authorizer(CARDS);
  const explained = new Map<string, Explanation>();

  const send = (res: ServerResponse, status: number, body: unknown) => {
    res.writeHead(status, { "content-type": "application/json", "x-content-type-options": "nosniff" });
    res.end(JSON.stringify(body));
  };

  const read = async (req: IncomingMessage) => {
    const chunks: Buffer[] = [];
    let size = 0;
    for await (const c of req) {
      size += c.length;
      if (size > 4096) throw new TooLarge();
      chunks.push(c);
    }
    try {
      return JSON.parse(Buffer.concat(chunks).toString("utf8") || "{}") ?? {};
    } catch {
      return {};
    }
  };

  async function route(req: IncomingMessage, res: ServerResponse) {
    const path = new URL(req.url ?? "/", "http://x").pathname;
    if (req.method === "GET") {
      if (path === "/") {
        res.writeHead(200, { "content-type": "text/html; charset=utf-8" });
        return res.end(page);
      }
      if (path === "/health") return send(res, 200, { ok: true });
      if (path === "/api/scenarios") return send(res, 200, SCENARIOS.map(({ groups, ...s }) => s));
      if (path === "/api/changes") return send(res, 200, Object.entries(CHANGES).map(([id, c]) => ({ id, title: c.title, summary: c.summary })));
      if (path === "/api/reliability") return send(res, 200, panel);
      if (path === "/api/eval") return send(res, 200, report);
      if (path === "/v1/cards") return send(res, 200, { data: [...live.cards.values()] });
    }
    if (req.method === "POST") {
      const body: any = await read(req);
      if (path === "/api/run") {
        const out = await runScenario(String(body.scenario), body.safe !== false);
        return out ? send(res, 200, out) : send(res, 404, { error: "unknown scenario" });
      }
      if (path === "/api/release") {
        const out = await releaseCheck(String(body.change));
        return out ? send(res, 200, out) : send(res, 404, { error: "unknown change" });
      }
      if (path === "/api/explain") {
        const run = await runScenario(String(body.scenario), true);
        const declined = run?.decisions.find((d) => !d.approved);
        if (!declined) return send(res, 409, { error: "nothing was declined in that scenario" });
        const cached = explained.get(String(body.scenario));
        if (cached) return send(res, 200, cached);
        const out = await explain(declined, body.model !== false);
        if (!out.source.startsWith("written by code")) explained.set(String(body.scenario), out);
        return send(res, 200, out);
      }
      if (path === "/v1/authorizations") {
        const key = String(req.headers["idempotency-key"] ?? "");
        if (!key || key.length > 100) return send(res, 400, { error: "Idempotency-Key header required (100 characters at most)" });
        const { card, merchant, amountCents } = body;
        if (typeof card !== "string" || typeof merchant !== "string" || !Number.isSafeInteger(amountCents) || amountCents <= 0)
          return send(res, 400, { error: "send card (string), merchant (string) and amountCents (positive integer)" });
        // Shared by every visitor and held in memory, so start over before it grows.
        if (live.seen.size >= 500) live = new Authorizer(CARDS);
        const out = await live.authorize({ key, cardId: card.slice(0, 40), merchant: merchant.slice(0, 80), amountCents });
        return send(res, out.reason === "key_reused" ? 409 : 200, out);
      }
    }
    send(res, 404, { error: "not found" });
  }

  return createServer((req, res) => {
    const started = Date.now();
    res.on("finish", () => {
      if (req.url !== "/health") console.log(JSON.stringify({ method: req.method, path: req.url, status: res.statusCode, ms: Date.now() - started }));
    });
    route(req, res).catch((err) => {
      if (err instanceof TooLarge) return send(res, 413, { error: "body too large" });
      console.error(JSON.stringify({ error: String(err) }));
      send(res, 500, { error: "internal error" });
    });
  });
}

if (process.argv[1]?.endsWith("server.ts")) {
  const port = Number(process.env.PORT ?? 8080);
  (await createApp()).listen(port, () => console.log(JSON.stringify({ listening: port })));
}
