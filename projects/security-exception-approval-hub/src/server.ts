import { createReadStream, existsSync, statSync } from "node:fs";
import { createServer, type IncomingMessage, type ServerResponse } from "node:http";
import { extname, join, resolve, sep } from "node:path";
import { fileURLToPath } from "node:url";
import { FLOW } from "./flow.js";
import { personById } from "./permissions.js";
import { LISTS } from "./provisioning.js";
import { Refused, Store } from "./store.js";

const TYPES: Record<string, string> = { ".html": "text/html; charset=utf-8", ".js": "text/javascript", ".css": "text/css" };

function send(res: ServerResponse, status: number, body: unknown): void {
  res.writeHead(status, { "content-type": "application/json", "cache-control": "no-store" });
  res.end(JSON.stringify(body));
}

async function readJson(req: IncomingMessage): Promise<Record<string, unknown>> {
  let size = 0;
  const chunks: Buffer[] = [];
  for await (const chunk of req) {
    size += chunk.length;
    if (size > 10_000) throw new Refused("Request is too large.", 413);
    chunks.push(chunk);
  }
  try {
    const parsed = JSON.parse(Buffer.concat(chunks).toString() || "{}");
    if (parsed && typeof parsed === "object") return parsed;
  } catch {
    /* handled below */
  }
  throw new Refused("Body must be a JSON object.", 400);
}

export function app(store: Store, webRoot: string) {
  return createServer(async (req, res) => {
    try {
      const url = new URL(req.url ?? "/", "http://local");
      const path = url.pathname;
      if (path === "/health") return send(res, 200, { ok: true });
      if (path === "/api/flow") return send(res, 200, FLOW);
      if (path === "/api/lists") return send(res, 200, LISTS);
      if (path.startsWith("/api/")) {
        // Stands in for Microsoft 365 sign-in: the visitor picks who to act as.
        const who = personById(url.searchParams.get("as") ?? "");
        if (!who) return send(res, 401, { error: "Pick who you are acting as." });
        if (req.method === "GET" && path === "/api/view") return send(res, 200, store.view(who));
        if (req.method !== "POST") return send(res, 404, { error: "Not found." });
        const body = await readJson(req);
        const decision = /^\/api\/requests\/([\w-]+)\/decision$/.exec(path);
        const rerun = /^\/api\/runs\/([\w-]+)\/resubmit$/.exec(path);
        if (path === "/api/requests") {
          const text = (k: string) => (typeof body[k] === "string" ? (body[k] as string) : "");
          store.submit(who, {
            type: text("type") as never,
            title: text("title"),
            system: text("system"),
            sensitivity: text("sensitivity") as never,
            severity: text("severity") as never,
            days: Number(body.days),
            justification: text("justification"),
          });
        } else if (decision) store.decide(who, decision[1], body.approve === true);
        else if (rerun) store.resubmit(who, rerun[1]);
        else if (path === "/api/ticketing") store.setTicketing(who, body.down === true);
        else if (path === "/api/clock") store.advance(Number(body.hours));
        else if (path === "/api/reset") store.reset();
        else return send(res, 404, { error: "Not found." });
        return send(res, 200, store.view(who));
      }
      let file = resolve(webRoot, "." + path);
      if (!file.startsWith(webRoot + sep) || !existsSync(file) || !statSync(file).isFile()) file = join(webRoot, "index.html");
      if (!existsSync(file)) return send(res, 404, { error: "Not found." });
      res.writeHead(200, { "content-type": TYPES[extname(file)] ?? "application/octet-stream" });
      createReadStream(file).pipe(res);
    } catch (err) {
      if (err instanceof Refused) return send(res, err.status, { error: err.message });
      console.error(err);
      send(res, 500, { error: "Something went wrong." });
    }
  });
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const webRoot = fileURLToPath(new URL("../web", import.meta.url));
  const port = Number(process.env.PORT ?? 8080);
  app(new Store(), webRoot).listen(port, "0.0.0.0", () => console.log(`listening on ${port}`));
}
