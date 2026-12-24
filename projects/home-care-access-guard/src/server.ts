import { readFileSync } from "node:fs";
import { createServer, type IncomingMessage, type ServerResponse } from "node:http";
import { join } from "node:path";
import { COLUMNS, matrix } from "./matrix";
import { check } from "./mergecheck";
import { handleCall } from "./receptionist";
import { FIXED, UNSAFE } from "./samples";

type Handler = (body: Record<string, unknown>) => unknown;
const routes = new Map<string, Handler>();
const open = (reason: string) => reason;
const app = { route: (method: string, path: string, _access: string, handler: Handler) => routes.set(`${method} ${path}`, handler) };

app.route("GET", "/health", open("uptime probe"), () => ({ status: "ok" }));
app.route("GET", "/api/samples", open("invented code samples"), () => ({ unsafe: UNSAFE, fixed: FIXED }));
app.route("GET", "/api/matrix", open("yes or no answers only"), () => ({ columns: COLUMNS, rows: matrix() }));
app.route("POST", "/api/call", open("demo line over invented data; the caller is checked inside"), (b) =>
  handleCall(String(b.phone ?? ""), String(b.words ?? "").slice(0, 500), b.guard !== false));
app.route("POST", "/api/check", open("parses the text, never runs it"), (b) => check(String(b.code ?? "")));

const page = readFileSync(join(__dirname, "../../public/index.html"));
const LIMIT = 20_000;

function send(res: ServerResponse, status: number, body: unknown) {
  res.writeHead(status, { "content-type": "application/json", "cache-control": "private, no-store" });
  res.end(JSON.stringify(body));
}

async function read(req: IncomingMessage): Promise<Record<string, unknown> | null> {
  let text = "";
  for await (const chunk of req) {
    text += chunk;
    if (text.length > LIMIT) return null;
  }
  return JSON.parse(text || "{}") ?? {};
}

export const server = createServer(async (req, res) => {
  try {
    const path = (req.url ?? "/").split("?")[0];
    if (req.method === "GET" && path === "/") {
      res.writeHead(200, { "content-type": "text/html; charset=utf-8", "x-content-type-options": "nosniff" });
      return res.end(page);
    }
    const handler = routes.get(`${req.method} ${path}`);
    if (!handler) return send(res, 404, { error: "not found" });
    const body = await read(req);
    if (!body) return send(res, 413, { error: `keep it under ${LIMIT} characters` });
    send(res, 200, handler(body));
  } catch {
    send(res, 400, { error: "that request could not be read" });
  }
});

if (require.main === module) server.listen(Number(process.env.PORT ?? 8080));
