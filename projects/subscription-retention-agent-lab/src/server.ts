import { readFileSync } from "node:fs";
import { createServer, type IncomingMessage, type ServerResponse } from "node:http";
import { runAgent, subscriberFor } from "./agent.ts";
import { propose, TACTICS } from "./tactics.ts";
import { writeMessage } from "./message.ts";
import { makeSubscribers } from "./data.ts";

const page = readFileSync(new URL("../public/index.html", import.meta.url));

export function createApp() {
  const send = (res: ServerResponse, status: number, body: unknown) => {
    res.writeHead(status, { "content-type": "application/json", "x-content-type-options": "nosniff" });
    res.end(JSON.stringify(body));
  };
  const body = async (req: IncomingMessage): Promise<any> => {
    const chunks: Buffer[] = [];
    let size = 0;
    for await (const c of req) {
      size += c.length;
      if (size > 4096) return {};
      chunks.push(c);
    }
    try {
      return JSON.parse(Buffer.concat(chunks).toString("utf8") || "{}") ?? {};
    } catch {
      return {};
    }
  };
  const clamp = (v: unknown, lo: number, hi: number, d: number) => (Number.isFinite(Number(v)) && v !== "" ? Math.min(hi, Math.max(lo, Number(v))) : d);

  let modelBusy = false;

  async function route(req: IncomingMessage, res: ServerResponse) {
    const url = new URL(req.url ?? "/", "http://x");
    if (req.method === "GET") {
      if (url.pathname === "/") {
        res.writeHead(200, { "content-type": "text/html; charset=utf-8" });
        return res.end(page);
      }
      if (url.pathname === "/health") return send(res, 200, { ok: true });
      if (url.pathname === "/api/tactics") return send(res, 200, TACTICS.map(({ id, name, offer }) => ({ id, name, offer })));
      if (url.pathname === "/api/subscribers") {
        const seed = clamp(url.searchParams.get("seed"), 1, 9999, 7);
        const top = makeSubscribers(3000, seed).sort((a, b) => b.risk - a.risk).slice(0, 8);
        return send(res, 200, top.map((s) => ({ ...s, proposed: propose(s) })));
      }
    }
    if (req.method === "POST") {
      const input = await body(req);
      if (url.pathname === "/api/run") return send(res, 200, runAgent(clamp(input.seed, 1, 9999, 7), clamp(input.budgetUsd, 0, 5000, 400)));
      if (url.pathname === "/api/message") {
        const seed = clamp(input.seed, 1, 9999, 7);
        const s = subscriberFor(seed, String(input.id));
        if (!s) return send(res, 400, { error: "unknown subscriber" });
        const t = propose(s);
        if (input.mode === "model") {
          if (modelBusy) return send(res, 429, { error: "the model is answering another visitor, try again in a moment" });
          modelBusy = true;
          try {
            return send(res, 200, { tactic: t, ...(await writeMessage(s, t, "model")) });
          } finally {
            modelBusy = false;
          }
        }
        return send(res, 200, { tactic: t, ...(await writeMessage(s, t, "bad")) });
      }
    }
    send(res, 404, { error: "not found" });
  }

  return createServer((req, res) => {
    route(req, res).catch((err) => {
      console.error(err);
      if (!res.headersSent) send(res, 500, { error: "internal error" });
    });
  });
}

if (import.meta.filename === process.argv[1]) {
  const port = Number(process.env.PORT ?? 8080);
  createApp().listen(port, () => console.log(`listening on ${port}`));
}
