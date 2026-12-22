import { readFileSync } from "node:fs";
import { createServer, type IncomingMessage, type ServerResponse } from "node:http";
import { join } from "node:path";
import { Engine, Refused } from "./engine.js";
import { ROOT, transformSample } from "./transform.js";

const TYPES: Record<string, string> = { "/": "text/html", "/app.js": "text/javascript", "/style.css": "text/css" };
const FILES: Record<string, string> = { "/": "index.html", "/app.js": "app.js", "/style.css": "style.css" };

let engine = new Engine(transformSample);

const send = (res: ServerResponse, status: number, type: string, body: string) => {
  res.writeHead(status, { "content-type": `${type}; charset=utf-8`, "cache-control": "no-store", "x-content-type-options": "nosniff" });
  res.end(body);
};
const json = (res: ServerResponse, status: number, body: unknown) => send(res, status, "application/json", JSON.stringify(body));

async function body(req: IncomingMessage): Promise<Record<string, string>> {
  let text = "";
  for await (const chunk of req) {
    text += chunk;
    if (text.length > 4096) throw new Refused("Request too large");
  }
  try {
    return text ? JSON.parse(text) : {};
  } catch {
    throw new Refused("Body must be JSON");
  }
}

createServer(async (req, res) => {
  const url = new URL(req.url ?? "/", "http://local");
  const path = url.pathname;
  try {
    if (req.method === "GET" || req.method === "HEAD") {
      if (path === "/health") return json(res, 200, { ok: true });
      if (path === "/api/state") return json(res, 200, engine.snapshot());
      const source = path.match(/^\/api\/(source|mapping)\/(vouchers|grants)$/);
      if (source) {
        const file = source[1] === "source" ? join(ROOT, "sample", `${source[2]}.xml`) : join(ROOT, "xslt", `${source[2]}.xsl`);
        return send(res, 200, "text/plain", readFileSync(file, "utf8"));
      }
      if (FILES[path]) return send(res, 200, TYPES[path]!, readFileSync(join(ROOT, "dist", "web", FILES[path]!), "utf8"));
    }
    if (req.method === "POST") {
      const input = await body(req);
      if (path === "/api/run") engine.run(engine.iface(input.iface ?? "").id);
      else if (path === "/api/crosswalk") engine.mapComponent(input.component ?? "", input.fund ?? "");
      else if (path === "/api/fix") engine.fix(Number(input.id), input);
      else if (path === "/api/reset") engine = new Engine(transformSample);
      else return json(res, 404, { error: "Not found" });
      return json(res, 200, engine.snapshot());
    }
    json(res, 404, { error: "Not found" });
  } catch (e) {
    if (e instanceof Refused) return json(res, 409, { error: e.message });
    console.error(e);
    json(res, 500, { error: "Server error" });
  }
}).listen(Number(process.env.PORT ?? 8080), "0.0.0.0");
