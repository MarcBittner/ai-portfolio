import { randomBytes } from "node:crypto";
import { readFileSync } from "node:fs";
import { createServer, type IncomingMessage, type ServerResponse } from "node:http";
import { HttpError, Platform, TENANTS } from "./service.ts";

const page = readFileSync(new URL("../public/index.html", import.meta.url));

export async function createApp(clock?: () => number) {
  const platform = await Platform.create(process.env.JWT_SECRET ?? randomBytes(32).toString("hex"), clock);

  const send = (res: ServerResponse, status: number, body: unknown, headers: Record<string, string> = {}) => {
    res.writeHead(status, { "content-type": "application/json", "x-content-type-options": "nosniff", ...headers });
    res.end(JSON.stringify(body));
  };

  const readBody = async (req: IncomingMessage) => {
    const chunks: Buffer[] = [];
    let size = 0;
    for await (const c of req) {
      size += c.length;
      if (size > 16_384) throw new HttpError(413, "body too large");
      chunks.push(c);
    }
    try {
      return JSON.parse(Buffer.concat(chunks).toString("utf8") || "{}") ?? {};
    } catch {
      throw new HttpError(400, "body is not valid JSON");
    }
  };

  async function route(req: IncomingMessage, res: ServerResponse) {
    const path = new URL(req.url ?? "/", "http://x").pathname;
    const auth = req.headers.authorization;
    const get = req.method === "GET";
    const post = req.method === "POST";

    if (get && path === "/") {
      res.writeHead(200, { "content-type": "text/html; charset=utf-8" });
      return res.end(page);
    }
    if (get && path === "/health") return send(res, 200, { ok: true });
    if (get && path === "/api/tenants") return send(res, 200, TENANTS);
    if (get && path === "/api/queue") return send(res, 200, platform.queueInfo());
    if (get && path === "/api/isolation") return send(res, 200, await platform.isolationChecks());
    if (get && path === "/api/parity") {
      const port = new URL(req.url ?? "/", "http://x").searchParams.get("port") === "truncating" ? "truncating" : "faithful";
      return send(res, 200, await platform.parity(port));
    }
    if (post && path === "/api/token") {
      const b = await readBody(req);
      return send(res, 200, platform.mint(String(b.tenant ?? ""), b.scope === "orders:read" ? "orders:read" : undefined));
    }
    if (post && path === "/api/worker/run") return send(res, 200, await platform.runWorker());
    if (post && path === "/api/worker/wait") return send(res, 200, platform.waitSeconds(31));

    if (post && path === "/api/orders") {
      const claims = platform.authenticate(auth, "orders:write");
      const r = await platform.createOrder(claims, String(req.headers["idempotency-key"] ?? ""), await readBody(req));
      return send(res, r.replay ? 200 : 201, r.order, { "idempotent-replay": String(r.replay) });
    }
    if (get && path === "/api/orders") return send(res, 200, await platform.listOrders(platform.authenticate(auth, "orders:read")));
    const one = /^\/api\/orders\/(\d{1,9})$/.exec(path);
    if (get && one) return send(res, 200, await platform.getOrder(platform.authenticate(auth, "orders:read"), Number(one[1])));
    if (get && path === "/api/ledger") return send(res, 200, await platform.ledger(platform.authenticate(auth, "orders:read")));
    if (get && path === "/api/dead-letters") return send(res, 200, platform.deadLetters(platform.authenticate(auth, "orders:read")));
    throw new HttpError(404, "not found");
  }

  return createServer((req, res) => {
    route(req, res).catch((e) => {
      if (e instanceof HttpError) return send(res, e.status, { error: e.message });
      console.error(e);
      send(res, 500, { error: "internal error" });
    });
  });
}

if (process.argv[1]?.endsWith("server.ts")) {
  const port = Number(process.env.PORT ?? 8080);
  (await createApp()).listen(port, "0.0.0.0", () => console.log(JSON.stringify({ listening: port })));
}
