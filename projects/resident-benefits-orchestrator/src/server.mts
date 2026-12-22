import { readFile } from "node:fs/promises";
import { type IncomingMessage, createServer } from "node:http";
import { parseScenario, runScenario, scaling } from "./app/scenario.mjs";

const root = new URL("../../", import.meta.url);
const page = await readFile(new URL("web/index.html", root), "utf8");
const decisions = await readFile(new URL("docs/decisions.md", root), "utf8");

async function body(req: IncomingMessage) {
  let text = "";
  for await (const chunk of req) {
    text += chunk;
    if (text.length > 4096) throw new Error("body too large");
  }
  return JSON.parse(text || "{}") as unknown;
}

export const server = createServer(async (req, res) => {
  const send = (code: number, type: string, content: string) => {
    res.writeHead(code, { "content-type": `${type}; charset=utf-8`, "x-content-type-options": "nosniff" });
    res.end(content);
  };
  const json = (code: number, value: unknown) => send(code, "application/json", JSON.stringify(value));
  const path = new URL(req.url ?? "/", "http://local").pathname;
  const started = performance.now();
  try {
    if (req.method === "GET" && path === "/health") return json(200, { ok: true });
    if (req.method === "GET" && path === "/") return send(200, "text/html", page);
    if (req.method === "GET" && path === "/decisions") return send(200, "text/plain", decisions);
    if (req.method === "POST" && path === "/api/run") return json(200, runScenario(parseScenario(await body(req))));
    if (req.method === "POST" && path === "/api/scaling") return json(200, scaling(parseScenario(await body(req))));
    return json(404, { error: "not found" });
  } catch {
    return json(400, { error: "bad request" });
  } finally {
    if (path !== "/health") console.log(JSON.stringify({ method: req.method, path, status: res.statusCode, ms: Math.round(performance.now() - started) }));
  }
});

server.listen(Number(process.env.PORT ?? 8080));
