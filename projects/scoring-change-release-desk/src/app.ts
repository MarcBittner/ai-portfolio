import { createReadStream, existsSync, statSync } from "node:fs";
import { createServer, type IncomingMessage, type ServerResponse } from "node:http";
import { extname, join, normalize } from "node:path";
import { Desk, DeskError } from "./desk";

const types: Record<string, string> = { ".html": "text/html; charset=utf-8", ".js": "text/javascript", ".css": "text/css" };

async function body(req: IncomingMessage): Promise<Record<string, unknown>> {
  let text = "";
  for await (const chunk of req) {
    text += chunk;
    if (text.length > 4096) throw new DeskError("Request too large", 413);
  }
  try {
    const parsed: unknown = JSON.parse(text || "{}");
    return parsed && typeof parsed === "object" ? (parsed as Record<string, unknown>) : {};
  } catch {
    throw new DeskError("Body is not JSON", 400);
  }
}

export function createApp(desk = new Desk(), webDir = join(__dirname, "..", "web")) {
  const json = (res: ServerResponse, status: number, value: unknown) => {
    res.writeHead(status, { "content-type": "application/json", "cache-control": "no-store" });
    res.end(JSON.stringify(value));
  };
  return createServer(async (req, res) => {
    try {
      const path = (req.url ?? "/").split("?")[0];
      if (path === "/health") return json(res, 200, { ok: true });
      if (req.method === "GET" && path === "/api/state") return json(res, 200, desk.view());
      if (req.method === "POST" && path === "/api/reset") {
        desk.reset();
        return json(res, 200, desk.view());
      }
      const match = /^\/api\/changes\/([a-z-]+)\/(approve|advance|rollback|preview)$/.exec(path);
      if (req.method === "POST" && match) {
        const [, id, action] = match;
        const data = await body(req);
        if (action === "preview") return json(res, 200, desk.preview(id, data.itemId, data.answer));
        if (action === "approve") desk.approve(id, data.note);
        else if (action === "advance") desk.advance(id);
        else desk.rollback(id);
        return json(res, 200, desk.view());
      }
      const file = join(webDir, normalize(path === "/" ? "/index.html" : path));
      if (req.method === "GET" && file.startsWith(webDir) && existsSync(file) && statSync(file).isFile()) {
        res.writeHead(200, { "content-type": types[extname(file)] ?? "application/octet-stream" });
        return void createReadStream(file).pipe(res);
      }
      json(res, 404, { error: "Not found" });
    } catch (error) {
      const known = error instanceof DeskError;
      if (!known) console.error(error);
      json(res, known ? error.status : 500, { error: known ? error.message : "Server error" });
    }
  });
}
