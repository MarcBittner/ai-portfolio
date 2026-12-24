import { readFile } from "node:fs/promises";
import { createServer, type ServerResponse } from "node:http";
import { INCIDENTS, incidentById, report, runIncident, sweep } from "./incidents.js";
import { NO_FIXES, type Fixes } from "./platform.js";

const PAGES: Record<string, [string, string]> = {
  "/": ["index.html", "text/html; charset=utf-8"],
  "/app.js": ["app.js", "text/javascript; charset=utf-8"],
  "/style.css": ["style.css", "text/css; charset=utf-8"],
};

function send(res: ServerResponse, status: number, body: unknown, type = "application/json"): void {
  res.writeHead(status, { "content-type": type, "cache-control": "no-store", "x-content-type-options": "nosniff" });
  res.end(typeof body === "string" || Buffer.isBuffer(body) ? body : JSON.stringify(body));
}

export function createApp() {
  return createServer(async (req, res) => {
    try {
      const url = new URL(req.url ?? "/", "http://local");
      if (req.method !== "GET") return send(res, 405, { error: "GET only" });
      if (url.pathname === "/health") return send(res, 200, { ok: true });
      const page = PAGES[url.pathname];
      if (page) return send(res, 200, await readFile(new URL(`../public/${page[0]}`, import.meta.url)), page[1]);
      if (url.pathname === "/api/incidents") return send(res, 200, INCIDENTS);
      if (!url.pathname.startsWith("/api/")) return send(res, 404, { error: "not found" });
      const incident = incidentById(url.searchParams.get("incident") ?? "");
      const rtt = Number(url.searchParams.get("rtt"));
      if (!incident || !Number.isInteger(rtt) || rtt < 40 || rtt > 2000) {
        return send(res, 400, { error: "incident must be a known id and rtt a whole number from 40 to 2000" });
      }
      const fixes: Fixes = { ...NO_FIXES, [incident.fix]: url.searchParams.get("fix") === "1" };
      if (url.pathname === "/api/run") return send(res, 200, runIncident(incident.id, rtt, fixes));
      if (url.pathname === "/api/sweep") return send(res, 200, sweep(incident.id, fixes));
      if (url.pathname === "/api/report") return send(res, 200, report(incident.id, rtt), "text/plain; charset=utf-8");
      return send(res, 404, { error: "not found" });
    } catch (error) {
      console.error(JSON.stringify({ level: "error", event: "http.failed", error: String(error) }));
      return send(res, 500, { error: "internal error" });
    }
  });
}
