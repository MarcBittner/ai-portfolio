import { readFileSync } from "node:fs";
import { createServer, type IncomingMessage, type ServerResponse } from "node:http";
import { desc } from "drizzle-orm";
import { recentAudit, receiveBilling, signBilling, signToken, snapshot, tick, verifyToken } from "./core.ts";
import { notifications, openStore, resetStore, users } from "./db.ts";
import { run } from "./graphql.ts";

const page = readFileSync(new URL("../public/index.html", import.meta.url));

export async function createApp() {
  const store = await openStore();
  let tail: Promise<unknown> = Promise.resolve();
  const locked = <T>(fn: () => Promise<T>): Promise<T> => {
    const next = tail.then(fn);
    tail = next.catch(() => {});
    return next;
  };

  const send = (res: ServerResponse, status: number, body: unknown) => {
    res.writeHead(status, { "content-type": "application/json", "x-content-type-options": "nosniff" });
    res.end(JSON.stringify(body));
  };
  const read = async (req: IncomingMessage) => {
    const chunks: Buffer[] = [];
    let size = 0;
    for await (const c of req) {
      size += c.length;
      if (size > 16_384) throw new TooLarge();
      chunks.push(c);
    }
    return Buffer.concat(chunks).toString("utf8");
  };
  const json = (text: string): any => {
    try {
      return JSON.parse(text || "{}") ?? {};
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
      if (path === "/api/state") {
        return send(res, 200, await locked(async () => ({
          ...(await snapshot(store.db, "fern")),
          kiln: (await snapshot(store.db, "kiln")).workspace,
          audit: await recentAudit(store.db),
          notifications: await store.db.select().from(notifications).orderBy(desc(notifications.id)).limit(30),
          users: await store.db.select().from(users),
        })));
      }
    }
    if (req.method === "POST") {
      const body = await read(req);
      if (path === "/graphql") {
        const { query, variables } = json(body);
        if (typeof query !== "string") return send(res, 400, { errors: [{ message: "query required" }] });
        const auth = String(req.headers.authorization ?? "").replace(/^Bearer /, "");
        const client = req.headers["x-client"] === "mobile" ? "mobile" : "web";
        const out = await locked(() => run({ store, who: { userId: verifyToken(auth), client, quiet: req.headers["x-quiet"] === "1" } }, query, variables));
        return send(res, 200, out);
      }
      if (path === "/api/login") {
        const { user, variant } = json(body);
        const ok = (await store.db.select().from(users)).some((u) => u.id === user);
        if (!ok) return send(res, 404, { error: "unknown demo user" });
        const token =
          variant === "expired" ? signToken(user, -60) : variant === "tampered" ? signToken(user === "ana" ? "ben" : "ana").replace(/\.[0-9a-f]{4}/, ".0000") : signToken(user);
        return send(res, 200, { token });
      }
      if (path === "/api/tick") {
        const { minutes } = json(body);
        return send(res, 200, await locked(() => tick(store, Math.min(Number(minutes) || 0, 240))));
      }
      if (path === "/api/reset") {
        await locked(() => resetStore(store));
        return send(res, 200, { ok: true });
      }
      if (path === "/webhooks/billing") {
        const sig = String(req.headers["x-signature"] ?? "");
        const out = await locked(() => receiveBilling(store, body, sig));
        return send(res, out.status, { result: out.result });
      }
      if (path === "/api/billing-event") {
        const raw = JSON.stringify(json(body));
        const out = await locked(() => receiveBilling(store, raw, signBilling(raw)));
        return send(res, out.status, { result: out.result });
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

class TooLarge extends Error {}

if (process.argv[1]?.endsWith("server.ts")) {
  const port = Number(process.env.PORT ?? 8080);
  (await createApp()).listen(port, () => console.log(JSON.stringify({ listening: port })));
}
