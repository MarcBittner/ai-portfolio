import { randomUUID } from "node:crypto";
import { readFileSync } from "node:fs";
import { createServer, type IncomingMessage, type ServerResponse } from "node:http";
import { HOMES } from "./domain.ts";
import { evaluate } from "./eval.ts";
import { execute } from "./graphql.ts";
import { gatewayChat } from "./model.ts";
import { datadogDashboard, datadogMonitors } from "./ops.ts";
import { Desk } from "./runtime.ts";

const root = (p: string) => readFileSync(new URL(`../${p}`, import.meta.url), "utf8");
const FILES: Record<string, [string, string]> = {
  "/": ["text/html", root("web/index.html")],
  "/app.js": ["text/javascript", root("dist/app.js")],
  "/docs/decision-record": ["text/plain", root("docs/decision-record.md")],
  "/docs/runbook": ["text/plain", root("docs/runbook.md")],
  "/docs/cdk-template": ["application/json", root("docs/template.json")],
};

// One private desk per visitor, so one person's outage drill never shows up for another.
const desks = new Map<string, Desk>();
function desk(id: string): Desk {
  const d = desks.get(id) ?? new Desk(gatewayChat, id);
  desks.delete(id);
  desks.set(id, d);
  if (desks.size > 200) desks.delete(desks.keys().next().value!);
  return d;
}

function send(res: ServerResponse, status: number, type: string, data: string) {
  res.writeHead(status, { "content-type": `${type}; charset=utf-8` });
  res.end(data);
}
const json = (res: ServerResponse, status: number, data: unknown) => send(res, status, "application/json", JSON.stringify(data));

async function body(req: IncomingMessage): Promise<any> {
  let raw = "";
  for await (const chunk of req) {
    raw += chunk;
    if (raw.length > 4000) throw new Error("request too large");
  }
  return JSON.parse(raw || "{}");
}

createServer(async (req, res) => {
  try {
    const path = new URL(req.url ?? "/", "http://x").pathname;
    const file = FILES[path];
    if (req.method === "GET") {
      if (file) return send(res, 200, file[0], file[1]);
      if (path === "/health") return json(res, 200, { ok: true });
      if (path === "/api/homes") return json(res, 200, HOMES);
      if (path === "/api/eval") return json(res, 200, await evaluate());
      if (path === "/api/datadog") return json(res, 200, { monitors: datadogMonitors(), dashboard: datadogDashboard() });
    }
    if (req.method === "POST" && path === "/graphql") {
      const b = await body(req);
      const sid = String(req.headers["x-session"] ?? randomUUID()).slice(0, 64);
      return json(res, 200, await execute(desk(sid), String(b.query ?? ""), b.variables));
    }
    json(res, 404, { error: "not found" });
  } catch (e) {
    json(res, 400, { error: (e as Error).message });
  }
}).listen(Number(process.env.PORT ?? 8080), "0.0.0.0");
