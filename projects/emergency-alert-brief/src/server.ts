import { createServer, type IncomingMessage, type ServerResponse } from "node:http";
import { readFile } from "node:fs/promises";
import { pathToFileURL } from "node:url";
import { buildIncidents } from "./brief.js";
import { ALERTS } from "./data.js";
import { evaluate } from "./eval.js";
import { checkProposals } from "./extract.js";
import { askModel } from "./llm.js";
import type { Alert } from "./types.js";

const root = new URL("../../", import.meta.url);
const STATIC: Record<string, [string, string]> = {
  "/": ["public/index.html", "text/html; charset=utf-8"],
  "/app.js": ["dist/web/app.js", "text/javascript; charset=utf-8"],
};

const send = (res: ServerResponse, status: number, body: unknown) => {
  res.writeHead(status, { "content-type": "application/json" });
  res.end(JSON.stringify(body));
};

async function readJson(req: IncomingMessage): Promise<any> {
  let text = "";
  for await (const chunk of req) {
    text += chunk;
    if (text.length > 20_000) throw new Error("request too large");
  }
  return JSON.parse(text || "{}");
}

export function visitorAlerts(input: unknown): Alert[] {
  if (!Array.isArray(input)) return [];
  return input.slice(0, 10).map((raw, i) => {
    const near = ALERTS.find((a) => a.id === raw?.near) ?? ALERTS[0]!;
    return {
      id: `V${i + 1}`,
      source: "text to 911",
      at: near.at,
      lat: near.lat,
      lon: near.lon,
      accuracyM: 40,
      device: {},
      note: String(raw?.note ?? "").slice(0, 300),
    };
  });
}

export const handler = async (req: IncomingMessage, res: ServerResponse) => {
  const path = (req.url ?? "/").split("?")[0]!;
  try {
    if (req.method === "GET" && path === "/health") return send(res, 200, { ok: true });
    if (req.method === "GET" && path === "/api/eval") return send(res, 200, evaluate());
    const file = req.method === "GET" ? STATIC[path] : undefined;
    if (file) {
      res.writeHead(200, { "content-type": file[1] });
      return res.end(await readFile(new URL(file[0], root)));
    }
    if (req.method === "POST" && (path === "/api/incidents" || path === "/api/read")) {
      const body = await readJson(req);
      const alerts = [...ALERTS, ...visitorAlerts(body.added)];
      if (path === "/api/incidents") {
        return send(res, 200, { incidents: buildIncidents(alerts, { merge: true, readText: true }), alerts: alerts.length });
      }
      const incident = buildIncidents(alerts, { merge: true, readText: true }).find((i) => i.id === body.incident);
      if (!incident) return send(res, 404, { error: "no such incident" });
      try {
        const checked = checkProposals(incident.alerts, await askModel(incident.alerts));
        return send(res, 200, { model: true, ...checked });
      } catch (error) {
        return send(res, 200, { model: false, facts: [], blocked: [], why: (error as Error).message });
      }
    }
    send(res, 404, { error: "not found" });
  } catch (error) {
    send(res, 400, { error: (error as Error).message });
  }
};

if (import.meta.url === pathToFileURL(process.argv[1] ?? "").href) {
  createServer(handler).listen(Number(process.env.PORT ?? 8080), "0.0.0.0");
}
