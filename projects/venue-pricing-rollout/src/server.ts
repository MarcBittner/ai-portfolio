import { createServer, type Server } from "node:http";
import { readFile } from "node:fs/promises";
import { extname, join, normalize } from "node:path";
import { fileURLToPath } from "node:url";
import { Rollout } from "./rollout.js";

const WEB = fileURLToPath(new URL("./web/", import.meta.url));
const TYPES: Record<string, string> = { ".html": "text/html; charset=utf-8", ".js": "text/javascript", ".css": "text/css" };

export function app(rollout = new Rollout()): Server {
  return createServer(async (req, res) => {
    const path = new URL(req.url ?? "/", "http://x").pathname;
    const json = (status: number, body: unknown) => {
      res.writeHead(status, { "content-type": "application/json", "cache-control": "no-store" });
      res.end(JSON.stringify(body));
    };
    if (path === "/health") return json(200, { ok: true });
    if (path === "/api/state") return json(200, rollout.state());
    if (path.startsWith("/api/")) {
      if (req.method !== "POST") return json(405, { error: "use POST" });
      let body = "";
      for await (const chunk of req) {
        body += chunk;
        if (body.length > 2000) return json(413, { error: "too large" });
      }
      try {
        const [, , action, id = ""] = path.split("/");
        if (action === "reset") rollout.reset();
        else if (action === "settings") rollout.setSettings(id, JSON.parse(body));
        else if (action === "dry-run") rollout.dryRun(id);
        else if (action === "go-live") rollout.goLive(id);
        else if (action === "roll-back") rollout.rollBack(id);
        else if (action === "save-playbook") rollout.savePlaybook(id);
        else if (action === "apply-playbook") rollout.applyPlaybook(id);
        else return json(404, { error: "not found" });
      } catch (e) {
        return json(400, { error: e instanceof Error ? e.message : "bad request" });
      }
      return json(200, rollout.state());
    }
    const file = join(WEB, normalize(path === "/" ? "/index.html" : path));
    try {
      const data = await readFile(file);
      res.writeHead(200, { "content-type": TYPES[extname(file)] ?? "application/octet-stream" });
      res.end(data);
    } catch {
      json(404, { error: "not found" });
    }
  });
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  app().listen(Number(process.env.PORT ?? 8080), "0.0.0.0");
}
