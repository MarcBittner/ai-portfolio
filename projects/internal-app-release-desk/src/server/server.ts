import { createReadStream, existsSync, statSync } from "node:fs";
import { createServer, type IncomingMessage, type ServerResponse } from "node:http";
import { extname, join, normalize } from "node:path";
import { ask, type Chat } from "./ask.js";
import { auditFile } from "./audit.js";
import type { Store } from "./store.js";
import { Refused, REVIEWERS } from "./workflow.js";

const TYPES: Record<string, string> = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".svg": "image/svg+xml" };
const MAX_BODY = 40_000;

async function body(req: IncomingMessage): Promise<any> {
  let text = "";
  for await (const chunk of req) {
    text += chunk;
    if (text.length > MAX_BODY) throw new Refused("That is too large.");
  }
  try {
    return JSON.parse(text || "{}");
  } catch {
    throw new Refused("The request is not valid JSON.");
  }
}

const str = (v: unknown, max = 20_000): string => {
  if (typeof v !== "string" || v.length > max) throw new Refused("Missing or oversized field.");
  return v;
};

function send(res: ServerResponse, status: number, data: unknown): void {
  res.writeHead(status, { "content-type": "application/json" });
  res.end(JSON.stringify(data));
}

export function server(store: Store, webDist: string, chat: Chat | null) {
  return createServer(async (req, res) => {
    const path = new URL(req.url ?? "/", "http://x").pathname;
    try {
      if (path === "/health") {
        await store.pool.query("select 1");
        return send(res, 200, { status: "ok" });
      }
      if (req.method === "GET" && path === "/api/state") return send(res, 200, { ...(await store.state()), reviewers: REVIEWERS });
      if (req.method === "POST" && path.startsWith("/api/")) {
        const input = await body(req);
        const [, , first, id, action] = path.split("/");
        if (first === "apps" && id && action === "edit") await store.edit(id, str(input.path, 200), str(input.content), "Information Systems", `Edited ${input.path}`);
        else if (first === "apps" && id && action === "fix") await store.applyFix(id, str(input.path, 200));
        else if (first === "apps" && id && action === "signoff") await store.signOff(id, str(input.reviewer, 80));
        else if (first === "apps" && id && action === "deploy") await store.deploy(id);
        else if (first === "scan") await store.scan();
        else if (first === "reset") await store.reset();
        else if (first === "check") return send(res, 200, { findings: auditFile(str(input.path, 200), str(input.content), (await store.state()).advisories) });
        else if (first === "ask") {
          const { apps } = await store.state();
          const summaries = apps.map((a) => ({ ...a, secrets: a.live ? a.live.secrets : a.secretsGranted, live: !!a.live }));
          return send(res, 200, await ask(str(input.question, 300), summaries, chat));
        } else return send(res, 404, { error: "Not found" });
        return send(res, 200, { ...(await store.state()), reviewers: REVIEWERS });
      }
      if (path.startsWith("/api/")) return send(res, 404, { error: "Not found" });
      let file = join(webDist, normalize(path));
      if (!file.startsWith(webDist) || !existsSync(file) || !statSync(file).isFile()) file = join(webDist, "index.html");
      res.writeHead(200, { "content-type": TYPES[extname(file)] ?? "application/octet-stream" });
      createReadStream(file).pipe(res);
    } catch (e) {
      if (e instanceof Refused) return send(res, 409, { error: e.message });
      console.error(e);
      send(res, 500, { error: "Something went wrong." });
    }
  });
}
