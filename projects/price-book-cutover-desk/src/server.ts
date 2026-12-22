import { randomBytes } from "node:crypto";
import { readFileSync } from "node:fs";
import { createServer, type IncomingMessage, type ServerResponse } from "node:http";
import { TENANTS } from "./data.ts";
import { HttpError, Platform, type Port, type Route } from "./platform.ts";

const page = readFileSync(new URL("../public/index.html", import.meta.url));

export async function createApp() {
  const platform = await Platform.create(process.env.JWT_SECRET ?? randomBytes(32).toString("hex"));

  const send = (res: ServerResponse, status: number, body: unknown) => {
    res.writeHead(status, { "content-type": "application/json", "x-content-type-options": "nosniff" });
    res.end(JSON.stringify(body));
  };

  const readBody = async (req: IncomingMessage): Promise<Record<string, unknown>> => {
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
    const url = new URL(req.url ?? "/", "http://x");
    const path = url.pathname;
    const get = req.method === "GET";
    const post = req.method === "POST";
    const port = (v: unknown): Port => (v === "faithful" ? "faithful" : "draft");

    if (get && path === "/") {
      res.writeHead(200, { "content-type": "text/html; charset=utf-8" });
      return res.end(page);
    }
    if (get && path === "/health") return send(res, 200, { ok: true });
    if (get && path === "/api/tenants") return send(res, 200, TENANTS.map(({ id, name, stores }) => ({ id, name, stores })));
    if (post && path === "/api/token") return send(res, 200, platform.mint(String((await readBody(req)).tenant ?? "")));

    const tenant = platform.authenticate(req.headers.authorization);
    if (get && path === "/api/parity") return send(res, 200, await platform.parity(tenant, port(url.searchParams.get("port"))));
    if (get && path === "/api/prices") return send(res, 200, await platform.prices(tenant, url.searchParams.get("store") ?? ""));
    if (post && path === "/api/route") {
      const b = await readBody(req);
      if (b.route !== "legacy" && b.route !== "shadow" && b.route !== "new") throw new HttpError(400, "route must be legacy, shadow or new");
      return send(res, 200, await platform.setRoute(tenant, b.route as Route, port(b.port)));
    }
    if (post && path === "/api/price-changes") {
      const b = await readBody(req);
      return send(res, 201, await platform.changePrice(tenant, String(b.store), String(b.sku), Number(b.priceMills)));
    }
    if (post && path === "/api/publish") return send(res, 200, await platform.publish(tenant, (await readBody(req)).redeliver === true));
    if (post && path === "/api/lake/export") return send(res, 200, await platform.exportToLake(tenant));
    if (get && path === "/api/isolation") return send(res, 200, await platform.isolation(tenant));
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
