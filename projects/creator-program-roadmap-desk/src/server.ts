import { readFileSync } from "node:fs";
import { createServer, type IncomingMessage, type ServerResponse } from "node:http";
import { join } from "node:path";
import { Desk, Refused } from "./desk";

const PUBLIC = join(__dirname, "..", "..", "public");
const FILES: Record<string, [string, string]> = {
  "/": ["index.html", "text/html; charset=utf-8"],
  "/app.js": ["app.js", "text/javascript"],
  "/style.css": ["style.css", "text/css"],
};

async function body(req: IncomingMessage): Promise<Record<string, unknown>> {
  let text = "";
  for await (const chunk of req) {
    text += chunk;
    if (text.length > 4000) throw new Refused("Request too large.", 413);
  }
  try {
    const parsed = JSON.parse(text || "{}");
    if (parsed && typeof parsed === "object") return parsed as Record<string, unknown>;
  } catch {
    // falls through to the refusal
  }
  throw new Refused("Send a JSON object.");
}

function send(res: ServerResponse, status: number, data: unknown): void {
  res.writeHead(status, { "content-type": "application/json" });
  res.end(JSON.stringify(data));
}

export function app(desk = new Desk()) {
  return createServer(async (req, res) => {
    const url = new URL(req.url ?? "/", "http://localhost");
    const path = url.pathname;
    try {
      if (req.method === "GET") {
        if (path === "/health") return send(res, 200, { ok: true });
        if (FILES[path]) {
          const [file, type] = FILES[path];
          res.writeHead(200, { "content-type": type });
          return res.end(readFileSync(join(PUBLIC, file)));
        }
        if (path === "/api/board") {
          const kind = url.searchParams.get("kind");
          return send(res, 200, { problems: desk.problems(kind === "brand" || kind === "agency" ? kind : "all"), plan: desk.plan(), accounts: desk.accounts() });
        }
        const one = path.match(/^\/api\/problems\/(\d+)$/);
        if (one) return send(res, 200, desk.detail(Number(one[1])));
      }
      if (req.method === "POST") {
        const data = await body(req);
        const decision = path.match(/^\/api\/problems\/(\d+)\/decision$/);
        if (decision) {
          desk.decide(Number(decision[1]), data.choice, data.reason);
          return send(res, 200, { ok: true });
        }
        if (path === "/api/calls") {
          desk.logCall(data.accountId, data.problemId, data.type, data.quote);
          return send(res, 201, { ok: true });
        }
        if (path === "/api/reset") {
          desk.reset();
          return send(res, 200, { ok: true });
        }
      }
      send(res, 404, { error: "Not found." });
    } catch (error) {
      if (error instanceof Refused) return send(res, error.status, { error: error.message });
      console.error(error);
      send(res, 500, { error: "Something went wrong." });
    }
  });
}

if (require.main === module) app().listen(Number(process.env.PORT ?? 8080), "0.0.0.0");
