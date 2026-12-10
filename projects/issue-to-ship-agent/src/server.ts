import { readFileSync } from "node:fs";
import { createServer, type IncomingMessage, type ServerResponse } from "node:http";
import { createApp } from "./app.js";
import { httpGateway } from "./model.js";

const app = createApp(httpGateway(process.env.LLM_GATEWAY_URL || "https://llm-gateway.demo.tanglement.ai"));
const page = readFileSync(new URL("../../public/index.html", import.meta.url));

const send = (res: ServerResponse, code: number, body: unknown) => {
  res.writeHead(code, { "content-type": "application/json" });
  res.end(JSON.stringify(body));
};

async function body(req: IncomingMessage): Promise<any> {
  let raw = "";
  for await (const chunk of req) {
    raw += chunk;
    if (raw.length > 2000) throw new Error("body too large");
  }
  return JSON.parse(raw || "{}");
}

createServer(async (req, res) => {
  try {
    const path = (req.url ?? "/").split("?")[0];
    if (req.method === "GET" && path === "/") {
      res.writeHead(200, { "content-type": "text/html; charset=utf-8" });
      return res.end(page);
    }
    if (req.method === "GET" && path === "/health") return send(res, 200, { status: "ok" });
    if (req.method === "GET" && path === "/api/reports") return send(res, 200, app.board());
    if (req.method === "POST" && path === "/api/runs") {
      const out = await app.start(String((await body(req)).reportId));
      return out ? send(res, 200, out) : send(res, 404, { error: "unknown report" });
    }
    const m = path.match(/^\/api\/runs\/([\w-]+)\/resume$/);
    if (req.method === "POST" && m) {
      const b = await body(req);
      const out = await app.resume(m[1], b.approved === true, b.badFix === true);
      return out ? send(res, 200, out) : send(res, 404, { error: "run not found or already resumed" });
    }
    send(res, 404, { error: "not found" });
  } catch (e) {
    console.error(e);
    send(res, 400, { error: "bad request" });
  }
}).listen(Number(process.env.PORT || 8080), () => console.log("listening"));
