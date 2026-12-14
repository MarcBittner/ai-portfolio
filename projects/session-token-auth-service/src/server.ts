import { readFile } from "node:fs/promises";
import { createServer, type IncomingMessage, type ServerResponse } from "node:http";
import { AuthError, AuthService, PERMISSIONS } from "./auth.ts";

export async function makeServer() {
  const svc = new AuthService();
  const page = await readFile(new URL("../public/index.html", import.meta.url));

  async function body(req: IncomingMessage): Promise<any> {
    let raw = "";
    for await (const chunk of req) {
      raw += chunk;
      if (raw.length > 4000) throw new AuthError(413, "request too large", "too_large");
    }
    try {
      return JSON.parse(raw || "{}") ?? {};
    } catch {
      throw new AuthError(400, "body is not JSON", "bad_json");
    }
  }

  function send(res: ServerResponse, status: number, data: unknown) {
    res.writeHead(status, { "content-type": "application/json" });
    res.end(JSON.stringify(data));
  }

  const bearer = (req: IncomingMessage) => req.headers.authorization?.match(/^Bearer (\S+)$/)?.[1] ?? "";

  return createServer(async (req, res) => {
    try {
      const { pathname, searchParams } = new URL(req.url ?? "/", "http://x");
      if (req.method === "GET") {
        if (pathname === "/") {
          res.writeHead(200, { "content-type": "text/html; charset=utf-8" });
          return res.end(page);
        }
        if (pathname === "/health") return send(res, 200, { ok: true });
        if (pathname === "/api/state") return send(res, 200, { ...svc.state(), permissions: PERMISSIONS });
        if (pathname === "/v1/authorize")
          return send(res, 200, svc.authorize(bearer(req), searchParams.get("action") ?? "", searchParams.get("tenant") ?? ""));
        if (pathname === "/v1/introspect") return send(res, 200, svc.verify(bearer(req)));
      }
      if (req.method === "POST") {
        const b = await body(req);
        if (pathname === "/v1/login") return send(res, 200, svc.login(b.email, b.password));
        if (pathname === "/v1/refresh") return send(res, 200, svc.refresh(b.refresh_token));
        if (pathname === "/v1/logout") return send(res, 200, svc.logout(bearer(req)));
        if (pathname === "/v1/service-token")
          return send(res, 200, svc.serviceToken(b.client_id, b.client_secret, Array.isArray(b.scopes) ? b.scopes.map(String) : []));
        if (pathname === "/api/rotate-key") return send(res, 200, svc.rotateKey());
        if (pathname === "/api/retire-old-keys") return send(res, 200, svc.retireOldKeys());
        if (pathname === "/api/advance") return send(res, 200, svc.advance(Number(b.seconds) || 0));
        if (pathname === "/api/reset") {
          svc.reset();
          return send(res, 200, { ok: true });
        }
      }
      send(res, 404, { error: "not found" });
    } catch (e) {
      if (e instanceof AuthError) return send(res, e.status, { error: e.message, code: e.code });
      console.error(e);
      send(res, 500, { error: "internal error" });
    }
  });
}

if (process.argv[1]?.endsWith("server.ts")) {
  const port = Number(process.env.PORT ?? 8080);
  (await makeServer()).listen(port, () => console.log(`listening on :${port}`));
}
