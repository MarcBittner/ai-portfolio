import { readFile } from "node:fs/promises";
import { createServer, type ServerResponse } from "node:http";
import { graphql } from "graphql";
import { type Chat, gatewayChat } from "./agent.ts";
import { rootFor, schema } from "./schema.ts";

export async function makeServer(chat: Chat = gatewayChat) {
  const page = await readFile(new URL("../public/index.html", import.meta.url));
  const send = (res: ServerResponse, status: number, data: unknown) => {
    res.writeHead(status, { "content-type": "application/json" });
    res.end(JSON.stringify(data));
  };

  return createServer(async (req, res) => {
    try {
      const { pathname } = new URL(req.url ?? "/", "http://x");
      if (req.method === "GET" && pathname === "/") {
        res.writeHead(200, { "content-type": "text/html; charset=utf-8" });
        return res.end(page);
      }
      if (req.method === "GET" && pathname === "/health") return send(res, 200, { ok: true });
      if (req.method === "POST" && pathname === "/graphql") {
        let raw = "";
        for await (const chunk of req) {
          raw += chunk;
          if (raw.length > 8000) return send(res, 413, { error: "request too large" });
        }
        let body: { query?: string; variables?: Record<string, unknown> };
        try {
          body = JSON.parse(raw || "{}");
        } catch {
          return send(res, 400, { error: "body is not JSON" });
        }
        const visitor = String(req.headers["x-demo-session"] ?? "anon").slice(0, 64);
        const result = await graphql({ schema, source: String(body.query ?? ""), rootValue: rootFor(visitor, chat), variableValues: body.variables });
        return send(res, 200, result);
      }
      send(res, 404, { error: "not found" });
    } catch (e) {
      console.error(e);
      send(res, 500, { error: "internal error" });
    }
  });
}

if (process.argv[1]?.endsWith("server.ts")) {
  const port = Number(process.env.PORT ?? 8080);
  (await makeServer()).listen(port, () => console.log(`listening on :${port}`));
}
