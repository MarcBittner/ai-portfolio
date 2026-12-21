import { createServer, type IncomingMessage, type ServerResponse } from "node:http";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { ApiError, IntegrationService } from "./integration";
import { openApiDocument } from "./openapi";

export function createApp(service = new IntegrationService(), publicDir = join(__dirname, "..", "public")) {
  const send = (res: ServerResponse, status: number, body: unknown, headers: Record<string, string> = {}) => {
    res.writeHead(status, { "content-type": "application/json", ...headers });
    res.end(JSON.stringify(body));
  };
  const readJson = async (req: IncomingMessage): Promise<unknown> => {
    let data = "";
    for await (const chunk of req) {
      data += chunk;
      if (data.length > 16000) throw new ApiError(413, "request_too_large", "Request body must be under 16 KB.");
    }
    if (!data.trim()) return {};
    try {
      return JSON.parse(data);
    } catch {
      throw new ApiError(400, "invalid_json", "Request body must be valid JSON.");
    }
  };

  return createServer(async (req, res) => {
    const url = new URL(req.url ?? "/", "http://x");
    const method = req.method ?? "GET";
    try {
      if (method === "GET" && url.pathname === "/health") return send(res, 200, { status: "ok", service: "delivery-integration-webhook-console" });
      if (method === "GET" && url.pathname === "/openapi.json") {
        const base = `${req.headers["x-forwarded-proto"] ?? "http"}://${req.headers.host ?? "localhost"}`;
        return send(res, 200, openApiDocument(base));
      }
      if (method === "GET" && (url.pathname === "/" || url.pathname === "/app.js")) {
        const file = url.pathname === "/" ? "index.html" : "app.js";
        res.writeHead(200, { "content-type": file === "index.html" ? "text/html; charset=utf-8" : "text/javascript; charset=utf-8" });
        return res.end(readFileSync(join(publicDir, file)));
      }

      if (url.pathname === "/api/demo" && method === "GET") return send(res, 200, service.state());
      if (url.pathname === "/api/clock/advance" && method === "POST") {
        const body = (await readJson(req)) as { seconds?: unknown };
        service.advanceClock(Number(body.seconds));
        return send(res, 200, { clock: service.nowIso(), events: [...service.events.values()] });
      }
      if (url.pathname === "/api/verify" && method === "POST") {
        const body = (await readJson(req)) as { eventId?: unknown; tamperBody?: unknown };
        return send(res, 200, service.verifyEventSignature(String(body.eventId ?? ""), body.tamperBody === true));
      }
      if (url.pathname === "/api/golive/sign" && method === "POST") {
        const body = (await readJson(req)) as { itemId?: unknown; signer?: unknown };
        return send(res, 200, { goLive: service.signGoLive(String(body.itemId ?? ""), String(body.signer ?? "")) });
      }
      if (url.pathname === "/api/golive/reset" && method === "POST") return send(res, 200, { goLive: service.resetGoLive() });

      const auth = req.headers.authorization;
      if (method === "POST" && url.pathname === "/v1/deliveries") {
        const key = service.authenticate(auth, "deliveries:write");
        const body = await readJson(req);
        const header = req.headers["idempotency-key"];
        const { delivery, replayed } = service.createDelivery(key.tenantId, Array.isArray(header) ? header[0] : header, body);
        return send(res, replayed ? 200 : 201, { delivery, replayed }, replayed ? { "Idempotency-Replayed": "true" } : {});
      }
      const statusMatch = url.pathname.match(/^\/v1\/deliveries\/([^/]+)\/status$/);
      if (method === "POST" && statusMatch) {
        const key = service.authenticate(auth, "deliveries:write");
        const body = (await readJson(req)) as { status?: unknown };
        return send(res, 200, service.updateStatus(key.tenantId, decodeURIComponent(statusMatch[1]), body.status));
      }
      const deliveryMatch = url.pathname.match(/^\/v1\/deliveries\/([^/]+)$/);
      if (method === "GET" && deliveryMatch) {
        const key = service.authenticate(auth, "deliveries:read");
        return send(res, 200, service.getDelivery(key.tenantId, decodeURIComponent(deliveryMatch[1])));
      }
      if (method === "POST" && url.pathname === "/v1/webhook-endpoints") {
        const key = service.authenticate(auth, "webhooks:manage");
        const { endpoint, secret } = service.createEndpoint(key.tenantId, await readJson(req));
        return send(res, 201, { endpoint: { ...endpoint, secret: undefined }, secret, note: "Store this signing secret now; reads only return a masked preview." });
      }
      if (method === "GET" && url.pathname === "/v1/webhook-endpoints") {
        const key = service.authenticate(auth, "webhooks:manage");
        const endpoints = [...service.endpoints.values()]
          .filter((e) => e.tenantId === key.tenantId)
          .map(({ secret, ...rest }) => ({ ...rest, secretPreview: `${secret.slice(0, 10)}…${secret.slice(-4)}` }));
        return send(res, 200, { endpoints });
      }
      const endpointMatch = url.pathname.match(/^\/v1\/webhook-endpoints\/([^/]+)$/);
      if (method === "PATCH" && endpointMatch) {
        const key = service.authenticate(auth, "webhooks:manage");
        return send(res, 200, service.updateEndpoint(key.tenantId, decodeURIComponent(endpointMatch[1]), await readJson(req)));
      }
      if (method === "GET" && url.pathname === "/v1/webhook-events") {
        const key = service.authenticate(auth, "webhooks:manage");
        return send(res, 200, { events: [...service.events.values()].filter((e) => e.tenantId === key.tenantId) });
      }
      const replayMatch = url.pathname.match(/^\/v1\/webhook-events\/([^/]+)\/replay$/);
      if (method === "POST" && replayMatch) {
        const key = service.authenticate(auth, "webhooks:manage");
        return send(res, 200, { event: service.replayEvent(key.tenantId, decodeURIComponent(replayMatch[1])) });
      }
      return send(res, 404, { error: { code: "not_found", message: "No such route." } });
    } catch (e) {
      if (e instanceof ApiError) return send(res, e.status, { error: { code: e.code, message: e.message } });
      return send(res, 500, { error: { code: "internal_error", message: "Unexpected error." } });
    }
  });
}
