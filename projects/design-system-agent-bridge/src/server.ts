import { createServer, type IncomingMessage } from "node:http";
import { readFileSync } from "node:fs";
import { COMPONENTS, TOKENS, llmsTxt, readiness } from "./registry.js";
import { mapTree, type FigmaNode } from "./figma.js";
import { SAMPLES } from "./samples.js";
import { ITEMS, rank } from "./feedback.js";
import { rpc } from "./mcp.js";

class BadRequest extends Error {}
const page = readFileSync("public/index.html", "utf8");

async function json(req: IncomingMessage): Promise<any> {
  let raw = "";
  for await (const chunk of req) {
    raw += chunk;
    if (raw.length > 50_000) throw new BadRequest("request too large");
  }
  try {
    return JSON.parse(raw || "{}");
  } catch {
    throw new BadRequest("request body must be JSON");
  }
}

createServer(async (req, res) => {
  const send = (status: number, data: unknown, type = "application/json") => {
    res.writeHead(status, { "content-type": type, "x-content-type-options": "nosniff" });
    res.end(typeof data === "string" ? data : JSON.stringify(data));
  };
  try {
    const url = req.url?.split("?")[0] ?? "/";
    if (req.method === "GET") {
      if (url === "/health") return send(200, { ok: true });
      if (url === "/") return send(200, page, "text/html; charset=utf-8");
      if (url === "/llms.txt") return send(200, llmsTxt(), "text/plain; charset=utf-8");
      if (url === "/api/components") return send(200, { components: COMPONENTS, tokens: TOKENS, readiness: readiness() });
      if (url.startsWith("/api/components/")) {
        const c = COMPONENTS.find((x) => x.name.toLowerCase() === decodeURIComponent(url.slice(16)).toLowerCase());
        return c ? send(200, c) : send(404, { error: "unknown component" });
      }
      if (url === "/api/samples") return send(200, Object.entries(SAMPLES).map(([id, s]) => ({ id, title: s.title, note: s.note, tree: s.tree })));
      if (url === "/api/feedback") return send(200, { items: ITEMS });
      return send(404, { error: "not found" });
    }
    if (req.method !== "POST") return send(405, { error: "method not allowed" });
    const b = await json(req);
    if (url === "/mcp") return send(200, rpc(b));
    if (url === "/api/map") {
      const tree: FigmaNode | undefined = typeof b.sample === "string" && Object.hasOwn(SAMPLES, b.sample) ? SAMPLES[b.sample].tree : b.tree;
      if (!tree || typeof tree !== "object" || typeof tree.type !== "string") throw new BadRequest("send a bundled sample id or a Figma node tree");
      return send(200, mapTree(tree));
    }
    if (url === "/api/rank") {
      const days = Number(b.budgetDays ?? 5);
      if (!Number.isFinite(days) || days < 1 || days > 30) throw new BadRequest("budgetDays must be between 1 and 30");
      return send(200, rank(ITEMS, days));
    }
    send(404, { error: "not found" });
  } catch (e) {
    if (e instanceof BadRequest) return send(400, { error: e.message });
    console.error(e);
    send(500, { error: "internal error" });
  }
}).listen(Number(process.env.PORT ?? 8080));
