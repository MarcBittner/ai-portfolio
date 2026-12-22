import { createServer } from "node:http";
import { readFile } from "node:fs/promises";
import { extname, join, normalize } from "node:path";
import { fileURLToPath } from "node:url";
import { parseOptions, planResponse } from "./api.js";

const web = fileURLToPath(new URL("../web/", import.meta.url));
const types: Record<string, string> = { ".html": "text/html; charset=utf-8", ".js": "text/javascript", ".css": "text/css" };

createServer(async (req, res) => {
  const url = new URL(req.url ?? "/", "http://local");
  const send = (status: number, type: string, body: string | Buffer) => {
    res.writeHead(status, { "content-type": type, "x-content-type-options": "nosniff" });
    res.end(body);
  };
  if (url.pathname === "/health") return send(200, "application/json", '{"ok":true}');
  if (url.pathname === "/api/plan") {
    const opts = parseOptions(url.searchParams);
    if (!opts) return send(400, "application/json", '{"error":"window must be 14, 30 or 60 and budget 0 to 20"}');
    return send(200, "application/json", JSON.stringify(planResponse(opts)));
  }
  const file = normalize(url.pathname === "/" ? "/index.html" : url.pathname);
  try {
    send(200, types[extname(file)] ?? "application/octet-stream", await readFile(join(web, file)));
  } catch {
    send(404, "text/plain", "not found");
  }
}).listen(Number(process.env.PORT ?? 8080));
